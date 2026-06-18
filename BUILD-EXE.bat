@echo off
title AquaEquity — Build EXE
color 0A
echo.
echo  ========================================
echo   Building AquaEquity Windows Installer
echo  ========================================
echo.
echo  Installing electron-builder...
npm install electron-builder --save-dev

echo.
echo  Building .exe installer (takes 3-10 minutes)...
npm run build

echo.
echo  ========================================
if exist dist (
  echo   Done! Your files are in the "dist" folder:
  echo.
  dir dist /b
) else (
  echo   Build may have failed. Check errors above.
)
echo  ========================================
echo.
pause
