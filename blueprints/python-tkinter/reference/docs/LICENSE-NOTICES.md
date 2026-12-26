# Dependencies and license notices

Project source uses CPython's standard library. Source distribution relies on the user's installed Python, Tcl/Tk and SQLite. Standalone bundles include whichever versions the build host supplies. Carry the CPython distribution license, Tcl and Tk notices, SQLite notice and licenses for any imported libraries when distributing a bundle. The packaging script pins PyInstaller 6.16.0 and its build environment in `requirements-build.txt`. Review actual wheels, bundled runtime files and their notices before publishing a native build.

The project's selected `LICENSE` concerns project source subject to rights-holder approval. It leaves all third-party notices in effect.
