// A Mach-O entry keeps the ad-hoc signature in the executable itself.
// A script's signature lives in extended attributes lost by plain ZIP readers.
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv) {
    char executable[PATH_MAX], path[PATH_MAX];
    uint32_t size = sizeof executable;
    if (_NSGetExecutablePath(executable, &size) || !realpath(executable, path)) {
        fputs("Cannot locate TouristTrophy.app\n", stderr);
        return 1;
    }
    char *slash = strrchr(path, '/');
    const char script[] = "/../Resources/AppRun";
    if (!slash || (size_t)(slash - path) + sizeof script > sizeof path) {
        fputs("Invalid TouristTrophy.app path\n", stderr);
        return 1;
    }
    memcpy(slash, script, sizeof script);
    char **args = calloc((size_t)argc + 2, sizeof *args);
    if (!args) return 1;
    args[0] = "/bin/sh";
    args[1] = path;
    for (int i = 1; i < argc; ++i) args[i + 1] = argv[i];
    execv(args[0], args);
    perror("Cannot start Tourist Trophy");
    return 1;
}
