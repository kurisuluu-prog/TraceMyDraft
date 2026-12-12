@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0"
if errorlevel 1 exit /b 1
python -B -X utf8 -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>&1
if not errorlevel 1 goto with_python
py -3 -B -X utf8 -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>&1
if not errorlevel 1 goto with_launcher
echo 刷新书架需要 Python 3.12 或更高版本。安装后请重新打开。
echo 无需安装也能查看虚构示例。请双击 examples 文件夹里的 demo.html。
echo Python downloads: https://www.python.org/downloads/
goto failed

:with_python
python -B -X utf8 "tools\bookshelf.py" --with-trail --open
goto finish

:with_launcher
py -3 -B -X utf8 "tools\bookshelf.py" --with-trail --open
:finish
if errorlevel 1 goto failed
popd
exit /b 0

:failed
pause
popd
exit /b 1
