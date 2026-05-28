from conan import ConanFile
from conan.errors import ConanInvalidConfiguration
from conan.tools.apple import fix_apple_shared_install_name
from conan.tools.files import (
    copy, get, rm, rmdir, export_conandata_patches
    )
from conan.tools.gnu import (
    Autotools, AutotoolsDeps, AutotoolsToolchain,
    PkgConfig, PkgConfigDeps
    )
from conan.tools.layout import basic_layout
from conan.tools.microsoft import (
    check_min_vs, is_msvc, unix_path, msvc_runtime_flag
    )
from conan.tools.system.package_manager import Apt
import os


class IpoptConan(ConanFile):
    name = "ipopt"
    license = "EPL-2.0"
    url = "https://github.com/sintef-ocean/conan-ipopt"
    homepage = "https://github.com/coin-or/Ipopt"
    description =\
        "Ipopt (Interior Point OPTimizer) is a" \
        " software package for large-scale nonlinear optimization."
    topics = ("optimization", "interior-point", "nonlinear", "nonconvex")
    settings = "os", "compiler", "build_type", "arch"
    package_type = "library"
    options = {
        "shared": [True, False],
        "fPIC": [True, False],
        "precision": ["single", "double"],
        "with_64bit_int": [True, False],
        "with_asl": [True, False],
        "with_hsl": [True, False],
        "with_mumps": [True, False],
        "with_spral": [True, False],
        "build_sipopt": [True, False],
        "with_mpiinit": [True, False]

    }
    default_options = {
        "shared": False,
        "fPIC": True,
        "precision": "double",
        "with_64bit_int": False,
        "with_asl": True,
        "with_hsl": False,
        "with_mumps": True,
        "with_spral": True,
        "build_sipopt": True,
        "with_mpiinit": True
    }

    @property
    def _settings_build(self):
        return getattr(self, "settings_build", self.settings)

    def export_sources(self):
        export_conandata_patches(self)

    def config_options(self):
        if self.settings.os == "Windows":
            del self.options.fPIC

    def configure(self):
        if self.options.shared:
            self.options.rm_safe("fPIC")

        self.options["mumps"].with_64bit_types = self.options.with_64bit_int
        self.options["spral"].with_64bit_types = self.options.with_64bit_int

    def layout(self):
        basic_layout(self, src_folder="src")

    def requirements(self):
        self.requires("openblas/0.3.30")
        if self.options.with_asl:
            self.requires("asl/1.0.1@sintef/stable")
        if self.options.with_hsl:
            self.requires("coinhsl/[>=2014.01.10]@sintef/stable")
        if self.options.with_mumps:
            self.requires("coinmumps/5.8.1@sintef/stable")
        if self.options.with_spral:
            self.requires("spral/2025.09.18@sintef/stable")

    def validate(self):
        if self.settings.os == "Windows" and self.options.shared:
            raise ConanInvalidConfiguration("Shared builds on Windows are not supported yet")

        if not self.options.with_mumps and not self.options.with_spral and not self.options.with_hsl:
            raise ConanInvalidConfiguration("At least one linear solver is required HSL, MUMPS, and SPRAL are supported)")

    def build_requirements(self):
        self.tool_requires("gnu-config/cci.20210814")
        if not self.conf.get("tools.gnu:pkg_config", check_type=str):
            self.tool_requires("pkgconf/[>=2.2 <3]")
        if self._settings_build.os == "Windows":
            self.win_bash = True
            if not self.conf.get("tools.microsoft.bash:path", check_type=str):
                self.tool_requires("msys2/cci.latest")
        if is_msvc(self):
            self.tool_requires("automake/1.16.5")

    def source(self):
        get(self, **self.conan_data["sources"][self.version], strip_root=True)

    # self.generators_folder
    def _add_lib_info(self, tc, lib_name, with_lib):
        lib = PkgConfig(
            self, lib_name,
            pkg_config_path=os.path.join(self.build_folder, "conan"))
        inc_def = ["-I" + " -I".join(lib.includedirs)]
        if len(lib.defines) > 0:
            inc_def.append("-D" + " -D".join(lib.defines))
        tc.configure_args.extend([
            f"--with-{with_lib}-cflags=" + " ".join(inc_def),
            f"--with-{with_lib}-lflags=" + " ".join(["-L" + " -L".join(lib.libdirs),
                                                     "-l" + " -l".join(lib.libs)]),
            ])

    def generate(self):
        at = AutotoolsDeps(self)
        at.generate()

        deps = PkgConfigDeps(self)
        deps.set_property("asl::asl", "pkg_config_custom_content", {"includedir": "${prefix}/include/asl"})
        deps.generate()

        tc = AutotoolsToolchain(self)
        yes_no = lambda v: "yes" if v else "no"
        bit_32_64 = lambda with64: "64" if with64 else "32"

        tc.configure_args.extend([
            "--disable-f77",
            "--disable-java",
            "--with-lapack=yes",
            f"--with-intsize={bit_32_64(self.options.with_64bit_int)}",
            f"--with-precision={self.options.precision}",
            f"--with-asl={yes_no(self.options.with_asl)}",
            f"--with-hsl={yes_no(self.options.with_hsl)}",
            f"--with-mumps={yes_no(self.options.with_mumps)}",
            f"--with-spral={yes_no(self.options.with_spral)}",
            f"--enable-sipopt={yes_no(self.options.build_sipopt)}",
            "--with-dot=no",
        ])

        # disable that (un)loading the Ipopt library initalizes (finalizes) MPI
        # if the MPI version of MUMPS is linked:
        if not self.options.with_mpiinit:
            tc.configure_args.append("--disable-mpiinit")

        tc.configure_args.append(f"--enable-msvc={msvc_runtime_flag(self)}")

        dep_info = self.dependencies["openblas"].cpp_info.aggregated_components()
        lib_flags = " ".join([f"-l{lib}" for lib in dep_info.libs + dep_info.system_libs])
        tc.configure_args.append(f"--with-lapack-lflags=-L{dep_info.libdir} {lib_flags}")

        if self.options.with_asl:
            self._add_lib_info(tc, "asl-asl", "asl")
        if self.options.with_hsl:
            self._add_lib_info(tc, "coinhsl", "hsl")
        if self.options.with_mumps:
            self._add_lib_info(tc, "coinmumps", "mumps")
        if self.options.with_spral:
            self._add_lib_info(tc, "spral", "spral")

        if is_msvc(self) and check_min_vs(self, "180", raise_invalid=False):
            tc.extra_cflags.append("-FS")
            tc.extra_cxxflags.append("-FS")
        env = tc.environment()

        if is_msvc(self):
            compile_wrapper = unix_path(self, self.conf.get("user.automake:compile-wrapper", check_type=str))
            ar_wrapper = unix_path(self, self.conf.get("user.automake:lib-wrapper", check_type=str))
            env.define("CC", f"{compile_wrapper} cl -nologo")
            env.define("CXX", f"{compile_wrapper} cl -nologo")
            env.define("LD", f"{compile_wrapper} link -nologo")
            env.define("AR", f"{ar_wrapper} lib")
            env.define("NM", "dumpbin -symbols")
            env.define("OBJDUMP", ":")
            env.define("RANLIB", ":")
            env.define("STRIP", ":")
        tc.generate(env)

    def build(self):
        if not is_msvc(self):
            for gnu_config in [
                self.conf.get("user.gnu-config:config_guess", check_type=str),
                self.conf.get("user.gnu-config:config_sub", check_type=str),
            ]:
                if gnu_config:
                    copy(self, os.path.basename(gnu_config),
                         src=os.path.dirname(gnu_config),
                         dst=self.source_folder)

        autotools = Autotools(self)
        autotools.configure()
        autotools.make()

    def package(self):
        copy(self, "LICENSE", src=self.source_folder, dst=os.path.join(self.package_folder, "licenses"))
        autotools = Autotools(self)
        autotools.install()
        rm(self, "*.la", os.path.join(self.package_folder, "lib"))
        rmdir(self, os.path.join(self.package_folder, "lib", "pkgconfig"))
        rmdir(self, os.path.join(self.package_folder, "share"))
        fix_apple_shared_install_name(self)

    def package_info(self):
        self.cpp_info.components["ipopt"].set_property("pkg_config_name", "ipopt")
        self.cpp_info.components["ipopt"].libs = ["ipopt"]
        self.cpp_info.components["ipopt"].includedirs.append(os.path.join("include", "coin-or"))
        if self.options.build_sipopt:
            self.cpp_info.components["sipopt"].set_property("pkg_config_name", "sipopt")
            self.cpp_info.components["sipopt"].libs = ["sipopt"]
            self.cpp_info.components["sipopt"].includedirs.append(os.path.join("include", "coin-or"))

        if self.options.with_asl:
            self.cpp_info.components["ipoptamplinterface"].set_property("pkg_config_name", "ipoptamplinterface")
            self.cpp_info.components["ipoptamplinterface"].libs = ["ipoptamplinterface"]
            self.cpp_info.components["ipoptamplinterface"].includedirs.append(os.path.join("include", "coin-or"))

        self.cpp_info.components["ipopt"].requires.append("openblas::openblas")

        if self.settings.os in ["Linux", "FreeBSD"]:
            self.cpp_info.components["ipopt"].system_libs.extend(["m", "dl"])
            self.cpp_info.components["sipopt"].system_libs.append("m")
            self.cpp_info.components["ipoptamplinterface"].system_libs.extend(["m", "dl"])
            # Assumes gfortran
            self.cpp_info.components["ipopt"].system_libs.extend(["gfortran", "quadmath"])

        if self.options.with_asl:
            self.cpp_info.components["ipoptamplinterface"].requires.append("asl::asl")
            self.cpp_info.components["ipoptamplinterface"].requires.append("ipopt")
        if self.options.with_hsl:
            self.cpp_info.components["ipopt"].requires.append("coinhsl::coinhsl")
        if self.options.with_mumps:
            self.cpp_info.components["ipopt"].requires.append("coinmumps::coinmumps")
        if self.options.with_spral:
            self.cpp_info.components["ipopt"].requires.append("spral::spral")

    def system_requirements(self):
        if self.settings.compiler == "gcc":
            # Depends on gcc version..
            Apt(self).install(["libgfortran5", "libquadmath0"])
