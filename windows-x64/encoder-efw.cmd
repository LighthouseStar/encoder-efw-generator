@echo off
rem Run the adjacent console executable and propagate its status to CMD.
"%~dp0encoder-efw.exe" %*
exit /b %errorlevel%
