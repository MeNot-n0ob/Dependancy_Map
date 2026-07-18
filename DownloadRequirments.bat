@echo off
echo Checking and installing required Python packages...
echo.

:: Only pygame needs to be installed via pip
pip uninstall pygame
pip install pygame-ce

echo.
echo Process complete!
pause
