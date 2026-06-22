@echo off
chcp 65001 >nul
title Olympus Arena - Servidor

cd /d "C:\Users\User\OneDrive - Grupo Marista\Faculdade\RACIOCÍNIO ALGORITÍMICO\OLYMPUS ARENA - PROJETO FINAL"

echo.
echo ========================================
echo   OLYMPUS ARENA - Sistema de Torneios
echo ========================================
echo.
echo Iniciando servidor...
echo.

python run.py

echo.
echo Servidor encerrado.
pause
