# Builds dist\Villa-Landscape-MCP-Setup.exe. Needs Python 3.12 or newer on Windows. Run from the repository root.
$ErrorActionPreference = "Stop"
if (-not (Test-Path .venv-build)) { python -m venv .venv-build }
$py = Resolve-Path .venv-build\Scripts\python.exe
& $py -m pip install -q . "pyinstaller==6.16.0" "pytest>=8"
if ($LASTEXITCODE) { throw "pip failed" }
& $py -m pytest -q tests
if ($LASTEXITCODE) { throw "tests failed" }
& $py -m PyInstaller --noconfirm --clean --onedir --console --name villa-landscape-mcp --specpath build --workpath build `
  --collect-data villa_landscape --collect-data ezdxf --copy-metadata villa-landscape-mcp --copy-metadata mcp --collect-submodules mcp.server --exclude-module tkinter installer\server_entry.py
if ($LASTEXITCODE) { throw "server build failed" }
$env:VILLA_TEST_EXE = Resolve-Path dist\villa-landscape-mcp\villa-landscape-mcp.exe
& $py -m pytest -q tests\test_server.py
if ($LASTEXITCODE) { throw "packaged server test failed" }
Remove-Item Env:VILLA_TEST_EXE
Copy-Item LICENSE.md, NOTICE dist\villa-landscape-mcp\
Remove-Item build\server.zip -ErrorAction SilentlyContinue
& $py -c "import shutil; shutil.make_archive('build/server','zip','dist/villa-landscape-mcp')"
$zip = Resolve-Path build\server.zip
& $py -m PyInstaller --noconfirm --clean --onefile --windowed --name Villa-Landscape-MCP-Setup --specpath build --workpath build --add-data "$zip;." installer\setup_app.py
if ($LASTEXITCODE) { throw "setup build failed" }
Get-Item dist\Villa-Landscape-MCP-Setup.exe | Select-Object Name, Length
