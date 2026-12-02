@echo off
setlocal
cd /d "%~dp0"

set "BLENDER_EXE=blender"
where blender >nul 2>&1
if errorlevel 1 (
    set "BLENDER_EXE=C:\Program Files\Blender Foundation\Blender 3.6\blender.exe"
)

echo [1/5] Building BENCH/ 3D store and rendering base views...
"%BLENDER_EXE%" --background --python build_bench_store.py > logs\blender_build.log 2>&1
if errorlevel 1 (
    echo ERROR: Blender build failed. Check logs\blender_build.log
    exit /b 1
)

echo [2/5] Adding overview annotations, legends and scale bars...
python add_annotations.py
if errorlevel 1 (
    echo ERROR: add_annotations.py failed.
    exit /b 1
)

echo [3/5] Rendering 7 zone close-ups and customer path base...
"%BLENDER_EXE%" --background --python render_zone_closeups.py > logs\blender_closeups.log 2>&1
if errorlevel 1 (
    echo ERROR: render_zone_closeups.py failed. Check logs\blender_closeups.log
    exit /b 1
)

echo [4/5] Annotating 7 zone close-up boards and customer path flow map...
python annotate_closeups.py
if errorlevel 1 (
    echo ERROR: annotate_closeups.py failed.
    exit /b 1
)

echo [5/5] Rendering 360 rotating isometric-to-topdown MP4 video...
"%BLENDER_EXE%" --background --python render_turntable_video.py > logs\blender_turntable.log 2>&1
if errorlevel 1 (
    echo ERROR: render_turntable_video.py failed. Check logs\blender_turntable.log
    exit /b 1
)

echo DONE! Outputs saved in output\
endlocal
