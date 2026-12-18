@echo off
chcp 65001 >nul
setlocal EnableExtensions
set "PYTHONUTF8=1"
title 回声机制 - 安装与初始化

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "ROOT=%%~fI"

echo.
echo ==================================================
echo   回声机制 · Windows 安装与初始化
echo ==================================================
echo 项目目录：%ROOT%
echo 所有依赖都安装在本项目的独立文件夹内，不会修改系统 PATH。
echo.

call "%SCRIPT_DIR%check_environment.bat" --no-pause
if errorlevel 1 goto :fail
call "%SCRIPT_DIR%_detect_python.bat"

if not exist "%ROOT%\.env" goto :create_env
echo [保留] 已存在 .env，不会覆盖你的配置。
goto :env_ready

:create_env
copy /Y "%ROOT%\.env.example" "%ROOT%\.env" >nul
if errorlevel 1 goto :env_failed
echo [创建] 已根据 .env.example 创建本地 .env 配置文件。

:env_ready
if not exist "%ROOT%\data" mkdir "%ROOT%\data"
if not exist "%ROOT%\backups" mkdir "%ROOT%\backups"

set "VENV_DIR=%ROOT%\backend\.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
if exist "%VENV_PY%" goto :venv_ready
if exist "%VENV_DIR%" goto :venv_broken
echo.
echo [1/4] 正在创建独立的 Python 虚拟环境……
%PYTHON_CMD% -m venv "%VENV_DIR%"
if errorlevel 1 goto :venv_failed
if not exist "%VENV_PY%" goto :venv_failed

:venv_ready
echo.
echo [2/4] 正在安装后端依赖……
echo 首次下载可能需要几分钟，请保持网络连接并耐心等待。
"%VENV_PY%" -m pip install --disable-pip-version-check --no-input --no-cache-dir --no-deps --use-deprecated=legacy-resolver --upgrade pip==26.3.1
if errorlevel 1 goto :pip_failed
"%VENV_PY%" -m pip install --disable-pip-version-check --no-input --requirement "%ROOT%\backend\requirements.lock"
if errorlevel 1 goto :pip_failed
"%VENV_PY%" -c "import sqlalchemy" >nul 2>nul
if not errorlevel 1 goto :sqlalchemy_ready
echo [提示] Windows 的应用控制策略阻止了 SQLAlchemy 的预编译扩展。
echo 正在自动改用 SQLAlchemy 官方纯 Python 安装模式，功能不变，仅运行稍慢……
set "DISABLE_SQLALCHEMY_CEXT=1"
"%VENV_PY%" -m pip install --disable-pip-version-check --no-input --no-cache-dir --force-reinstall --no-deps --no-binary SQLAlchemy SQLAlchemy==2.1.10
set "SQLALCHEMY_FALLBACK_RESULT=%ERRORLEVEL%"
set "DISABLE_SQLALCHEMY_CEXT="
if not "%SQLALCHEMY_FALLBACK_RESULT%"=="0" goto :pip_failed
"%VENV_PY%" -c "import sqlalchemy" >nul 2>nul
if errorlevel 1 goto :pip_failed

:sqlalchemy_ready

echo.
echo [3/4] 正在执行数据库迁移。已有数据库不会被删除或重建……
pushd "%ROOT%\backend"
"%VENV_PY%" -m alembic upgrade head
set "MIGRATE_RESULT=%ERRORLEVEL%"
popd
if not "%MIGRATE_RESULT%"=="0" goto :migrate_failed

echo.
echo [4/4] 正在安装前端依赖……
pushd "%ROOT%\frontend"
call npm ci --no-audit --no-fund
set "NPM_RESULT=%ERRORLEVEL%"
popd
if not "%NPM_RESULT%"=="0" goto :npm_failed

echo.
echo ==================================================
echo   [完成] 安装和数据库初始化均已成功！
echo ==================================================
echo 下一步：双击 scripts\start_windows.bat 启动回声机制。
echo 启动后浏览器会打开 http://127.0.0.1:5173
echo.
if /i not "%~1"=="--no-pause" pause
endlocal
exit /b 0

:env_failed
echo [错误] 无法创建 .env。请确认项目目录可写，或手动将 .env.example 复制为 .env。
goto :fail

:venv_broken
echo [错误] 检测到不完整的虚拟环境文件夹：%VENV_DIR%
echo 为保护你的文件，脚本不会自动删除它。请先将其重命名备份，再重新运行本脚本。
goto :fail

:venv_failed
echo [错误] 无法创建 Python 虚拟环境。请检查磁盘空间和目录写入权限。
goto :fail

:pip_failed
echo [错误] 后端依赖安装失败。请检查网络，稍后重新运行本脚本；已有文件不会被删除。
goto :fail

:migrate_failed
echo [错误] 数据库迁移失败。请查看上方 Alembic 的提示；不要手动删除数据库，先保留现场。
goto :fail

:npm_failed
echo [错误] 前端依赖安装失败。请检查网络，稍后重新运行本脚本。
goto :fail

:fail
echo.
echo [未完成] 本次安装没有全部成功，请根据上方中文提示处理。
echo 再次运行本脚本是安全的：不会覆盖 .env，也不会删除或重建已有数据库。
echo.
if /i not "%~1"=="--no-pause" pause
endlocal
exit /b 1
