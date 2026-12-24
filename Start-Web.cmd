@echo off
setlocal
pushd "%~dp0" || exit /b 1
echo Starting the NucleiPocketViewer3D web preview...
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -X utf8 web\serve.py
) else (
    py -3 web\serve.py
)
if errorlevel 1 (
    echo Could not start the preview. See web\README.md for static hosting options.
    pause
    popd
    exit /b 1
)
popd
