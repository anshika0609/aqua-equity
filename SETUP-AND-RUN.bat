@echo off
title AquaEquity — Setup
color 0B
echo.
echo  ========================================
echo   AquaEquity Desktop App — Setup
echo  ========================================
echo.

:: Check Node.js
node --version >nul 2>&1
if %errorlevel% neq 0 (
  echo  [ERROR] Node.js not found!
  echo  Please install from: https://nodejs.org
  echo  Then run this file again.
  pause
  exit /b 1
)
echo  [OK] Node.js found

:: Check npm
npm --version >nul 2>&1
if %errorlevel% neq 0 (
  echo  [ERROR] npm not found. Reinstall Node.js.
  pause
  exit /b 1
)
echo  [OK] npm found

echo.
echo  Installing Electron (this takes 2-5 minutes)...
echo.
npm install
if %errorlevel% neq 0 (
  echo  [ERROR] npm install failed. Check your internet connection.
  pause
  exit /b 1
)

echo.
echo  ========================================
echo   Setup complete! Launching AquaEquity...
echo  ========================================
echo.
npm start
