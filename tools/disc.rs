//! Developer adapter for the existing GT4Recomp Tourist Trophy disc library.
use gt4l_disc::{cnf, elf, iso::Iso, tt_elf, TtPins};
use std::{env, error::Error, fs, path::Path};

fn check_program(bytes: &[u8]) -> Result<(), &'static str> {
    if bytes.len() < 52 || !bytes.starts_with(b"\x7fELF\x01\x01\x01")
        || bytes[16..20] != [2, 0, 8, 0] || bytes[42..44] != [32, 0]
    {
        return Err("Expected a 32-bit little-endian MIPS executable");
    }
    let word = |at| u32::from_le_bytes(bytes[at..at + 4].try_into().unwrap()) as usize;
    let entry = word(24);
    let start = word(28);
    let count = u16::from_le_bytes([bytes[44], bytes[45]]) as usize;
    if start < 52 || start + count * 32 > bytes.len() || entry % 4 != 0 {
        return Err("Invalid ELF program header");
    }
    let mut runnable = false;
    for i in 0..count {
        let p = start + i * 32;
        if word(p) != 1 {
            continue;
        }
        let base = word(p + 8);
        let size = word(p + 16);
        let memory = word(p + 20);
        if word(p + 4) + size > bytes.len() || size > memory || base + memory > 32 << 20 {
            return Err("Invalid EE load segment");
        }
        runnable |= word(p + 24) & 1 != 0 && (base..base + size).contains(&entry);
    }
    runnable.then_some(()).ok_or("EE entry is outside executable code")
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = env::args_os().collect();
    if args.len() != 3 {
        return Err("usage: tt-disc IMAGE.iso OUTPUT_DIRECTORY".into());
    }
    let image = Path::new(&args[1]);
    let mut iso = Iso::open(image)?;
    let cnf_file = iso.find("SYSTEM.CNF;1")?;
    let config = cnf::parse(&iso.read(&cnf_file, 4096)?).map_err(|error| {
        if error.starts_with("unsupported BOOT2") {
            format!("Custom boot loader is not supported: {error}")
        } else {
            error
        }
    })?;
    let filename = match (config.serial.as_str(), config.video_mode.as_str()) {
        ("SCUS-97502", "NTSC") => "SCUS_975.02",
        ("SCES-53372", "PAL") => "SCES_533.72",
        _ => return Err(format!(
            "Expected Tourist Trophy USA (NTSC) or Europe (PAL), found {} {}",
            config.serial, config.video_mode
        )
        .into()),
    };
    let volume = iso.find("TT.VOL;1")?;
    if volume.size_bytes == 0
        || volume.extent_sector * 2048 + volume.size_bytes > iso.length_bytes()
    {
        return Err("TT.VOL is empty or truncated".into());
    }
    if iso.length_bytes() < iso.volume_space_bytes() {
        return Err("Truncated ISO volume".into());
    }
    // Use the donor's file inventory and reconstruction policy, not its
    // fixed-build code hashes. This port translates the selected program.
    let pins = TtPins::embedded()?;
    let mut dependencies = String::new();
    for file in &pins.code_files {
        let path = if file.path == pins.boot_path { &config.boot_path } else { &file.path };
        let entry = iso.find_path(path)?;
        let bytes = iso.read(&entry, 4 << 20)?;
        if path == &config.boot_path {
            check_program(&bytes).map_err(|s| format!("Invalid boot loader: {s}"))?;
            if !bytes.windows(7).any(|s| s.eq_ignore_ascii_case(b"core.tt")) {
                return Err("Custom loader: missing Tourist Trophy CORE.TT reference".into());
            }
        } else if bytes.is_empty()
            || (file.path.ends_with(".IRX;1") && !bytes.starts_with(b"\x7fELF"))
        {
            return Err(format!("Invalid dependency: {}", file.path).into());
        }
        if file.path != "/SYSTEM.CNF;1" {
            dependencies.push_str(&format!("{}  {}\n", elf::sha256_hex(&bytes), path));
        }
    }
    let core = iso.find("CORE.TT;1")?;
    let program = tt_elf::derive(&iso.read(&core, 8 << 20)?, pins.data_bss_bytes)?;
    check_program(&program)?;
    let output = Path::new(&args[2]).join(filename);
    let manifest = output.with_file_name("dependencies.sha256");
    if manifest.exists() && fs::read(&manifest)? != dependencies.as_bytes() {
        return Err("Existing dependencies differ; use a fresh build directory".into());
    }
    if output.exists() {
        if fs::read(&output)? != program {
            return Err("Existing program differs; use a fresh build directory".into());
        }
    } else {
        fs::create_dir_all(&args[2])?;
        fs::write(output, &program)?;
    }
    if !manifest.exists() {
        fs::write(manifest, dependencies)?;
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
