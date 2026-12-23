@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
for %%F in (backend\app\main.py backend\app\forecast_runs.py backend\app\ml_duration.py ml\models\unit_cycle_rf.joblib ml\models\equipment_rf.joblib data\reference\active-reference-profile.json frontend\workshop-3d.js defense\evidence.js demo\seed_advisor.py compose.override.yaml) do (
  if not exist "%%F" (
    echo Open the combined project with both contributors' changes. Missing file %%F
    goto fail
  )
)
set "WEB_PORT=8090"
set "API_PORT=8091"
set "STACK=docker compose -p sylva-advisor -f compose.yaml -f compose.override.yaml"
docker info --format "{{.ServerVersion}}" >nul 2>&1
if errorlevel 1 (
  echo Start Docker Desktop and wait for the engine to be ready.
  goto fail
)
%STACK% up --build -d --wait db api web
if errorlevel 1 goto fail
%STACK% exec -T api python - < "demo\seed_advisor.py"
if errorlevel 1 goto fail
for %%P in (api/health defense/ ml/ workshop-3d.js) do (
  curl.exe --noproxy "*" --fail --silent --show-error --max-time 15 --output NUL "http://127.0.0.1:8090/%%P"
  if errorlevel 1 goto fail
)
echo Manager  http://127.0.0.1:8090/#orders
echo Study    http://127.0.0.1:8090/defense/
echo Model    http://127.0.0.1:8090/ml/
echo API      http://127.0.0.1:8091/docs
popd
if /i not "%~1"=="--no-browser" start "" "http://127.0.0.1:8090/#orders"
exit /b 0

:fail
echo Startup did not finish. See the message above and check ports 8090 and 8091.
popd
if /i not "%~1"=="--no-browser" pause
exit /b 1
