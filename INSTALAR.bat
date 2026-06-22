@echo off
chcp 65001 >nul
title Instalação - Olympus Arena

cd /d "%~dp0"

echo.
echo ========================================
echo   INSTALAÇÃO - Olympus Arena
echo ========================================
echo.
echo Instalando dependências...
echo.

python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo.
echo ========================================
echo   INSTALAÇÃO CONCLUÍDA!
echo ========================================
echo.
echo Agora você pode iniciar o servidor:
echo - Clique 2x no arquivo "INICIAR_SERVIDOR.bat"
echo.
pause
