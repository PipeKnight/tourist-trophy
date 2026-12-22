//! Developer adapter for the existing GT4Recomp Tourist Trophy disc library.
use gt4l_disc::{cnf, elf, iso::Iso, tt, TtPins};
use std::{env, error::Error, fs, path::Path};

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = env::args_os().collect();
    if args.len() != 3 {
        return Err("usage: tt-disc IMAGE.iso OUTPUT_DIRECTORY".into());
    }
    let image = Path::new(&args[1]);
    let mut iso = Iso::open(image)?;
    let cnf_file = iso.find("SYSTEM.CNF;1")?;
    let config = cnf::parse(&iso.read(&cnf_file, 4096)?)?;
    if config.serial != "SCUS-97502" || config.video_mode != "NTSC" {
        return Err(format!(
            "Expected Tourist Trophy USA, found {} {}",
            config.serial, config.video_mode
        )
        .into());
    }
    let volume = iso.find("TT.VOL;1")?;
    if volume.size_bytes == 0
        || volume.extent_sector * 2048 + volume.size_bytes > iso.length_bytes()
    {
        return Err("TT.VOL is empty or truncated".into());
    }
    let pins = TtPins::embedded()?;
    tt::precheck(image, &pins)?;
    let (_, program) = tt::extract_and_derive(image, &pins)?;
    let output = Path::new(&args[2]).join(&pins.derived_file);
    if output.exists() {
        if fs::read(&output)? != program {
            return Err("Existing program differs; use a fresh build directory".into());
        }
    } else {
        fs::create_dir_all(&args[2])?;
        fs::write(output, &program)?;
    }
    println!(
        "{} v{} {} | TT.VOL {} bytes | EE ELF {} bytes, SHA-256 {}",
        config.serial,
        config.version,
        config.video_mode,
        volume.size_bytes,
        program.len(),
        elf::sha256_hex(&program)
    );
    Ok(())
}
