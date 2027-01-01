import os
import subprocess
import sys
import tarfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ocgcore import LIBRARY_NAME

CORE = ("edo9300/ygopro-core", "e7f3e9b461c09c1aca63a291883bb33ac21d6f58")
LUA = ("lua/lua", "6e22fedb74cf0c9b6656e9fce8b7331db847c605")  # the commit the engine pins as a submodule
# the engine compiles these Lua files as C++, with its own configuration header in front
LUA_FILES = (
    "lapi lauxlib lbaselib lcode lctype ldebug ldo ldump lfunc lgc liolib llex lmathlib lmem lobject "
    "lopcodes lparser lstate lstring lstrlib ltable ltablib ltm lundump lvm lzio"
).split()
ROOT = Path(__file__).resolve().parents[1]
BUILD_DIR = ROOT / "build"
LIBRARY = ROOT / "data" / LIBRARY_NAME
COMPILER = os.environ.get("CXX", "g++")
COMMON_FLAGS = ["-std=c++17", "-O2", "-DNDEBUG", "-fPIC"]


def download(repository, commit):
    """Fetch and unpack one repository at one commit; returns the unpacked directory."""
    target = BUILD_DIR / repository.split("/")[1]
    if not target.exists():
        archive = BUILD_DIR / f"{target.name}.tar.gz"
        urllib.request.urlretrieve(f"https://codeload.github.com/{repository}/tar.gz/{commit}", archive)
        with tarfile.open(archive) as bundle:
            bundle.extractall(target, filter="data")
    return next(path for path in target.iterdir() if path.is_dir())


def compile_file(source, flags):
    """Compile one source file; returns the object file."""
    target = BUILD_DIR / "obj" / f"{source.parent.name}_{source.stem}.o"
    subprocess.run([COMPILER, "-c", *COMMON_FLAGS, *flags, str(source), "-o", str(target)], check=True)
    return target


def main():
    (BUILD_DIR / "obj").mkdir(parents=True, exist_ok=True)
    LIBRARY.parent.mkdir(exist_ok=True)
    core, lua = download(*CORE), download(*LUA)
    core_flags = ["-fno-rtti", "-DOCGCORE_EXPORT_FUNCTIONS", f"-I{lua}"]
    lua_flags = ["-x", "c++", "-include", str(core / "lua" / "luaconf-customize.h")]
    jobs = [(source, core_flags) for source in sorted(core.glob("*.cpp"))]
    jobs += [(lua / f"{name}.c", lua_flags) for name in LUA_FILES]
    with ThreadPoolExecutor(max_workers=os.cpu_count()) as pool:
        objects = list(pool.map(lambda job: compile_file(*job), jobs))
    # a static link keeps the library free of compiler runtime DLLs on Windows
    link_flags = ["-static"] if sys.platform == "win32" else []
    subprocess.run([COMPILER, "-shared", *link_flags, "-o", str(LIBRARY), *map(str, objects)], check=True)
    print(f"built {LIBRARY} from {CORE[0]}@{CORE[1][:7]} with {len(objects)} object files")


if __name__ == "__main__":
    main()
