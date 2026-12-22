# 수집기를 실행 파일 하나로 묶는다. 파이썬이 없어도 더블클릭으로 돈다.
#
# 쓰는 법: powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
#
# 실행 파일은 저장소 맨 위에 생긴다. 수집기가 실행 파일 옆의 data 폴더에 쓰므로
# 여기에 두어야 지금까지 쌓인 기록을 그대로 이어 쓴다. 깃허브에는 올라가지 않는다.
# 묶는 동안 생기는 파일은 data\build 아래에 둔다.

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$build = Join-Path $repo "data\build"
$entry = Join-Path $build "entry.py"

New-Item -ItemType Directory -Force $build | Out-Null
Set-Content -Encoding ascii $entry "from collector.app import main`nmain()"

Push-Location $repo
try {
    # pystray는 윈도우용 부품을 실행 중에 골라 불러와서 묶는 도구가 못 찾는다. 이름을 알려 준다.
    uv run pyinstaller --onefile --noconsole --noconfirm `
        --name aram-mayhem-collector `
        --distpath $repo --workpath $build --specpath $build `
        --paths $repo --hidden-import pystray._win32 `
        $entry
    if ($LASTEXITCODE -ne 0) { throw "pyinstaller failed with exit code $LASTEXITCODE" }
} finally {
    Pop-Location
}
Write-Host "built: $(Join-Path $repo 'aram-mayhem-collector.exe')"
