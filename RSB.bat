@echo off
rem Comando unico do Real Sudeste Brasil (D-50). Exemplos:
rem   RSB.bat gerar rio_piloto
rem   RSB.bat conferir rio_piloto
rem   RSB.bat instalar rio_piloto   (com o jogo FECHADO)
"%~dp0ferramentas\knoxmap-1.8.7.2\.venv\Scripts\python.exe" -I -X utf8 "%~dp0scripts\rsb.py" %*
