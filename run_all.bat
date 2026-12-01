@echo off
setlocal
cd /d "%~dp0"

set "BLENDER_EXE=blender"
where blender >nul 2>&1
if errorlevel 1 (
    set "BLENDER_EXE=C:\Program Files\Blender Foundation\Blender 3.6\blender.exe"
)

echo [1/2] Building BENCH/ 3D store and rendering base views...
"%BLENDER_EXE%" --background --python build_bench_store.py > logs\blender_build.log 2>&1
if errorlevel 1 (
    echo ERROR: Blender build failed. Check logs\blender_build.log
    exit /b 1
)

echo [2/2] Adding annotations, legends and scale bars...
python add_annotations.py
if errorlevel 1 (
    echo ERROR: add_annotations.py failed.
    exit /b 1
)

echo DONE! Outputs saved in output\
endlocal
