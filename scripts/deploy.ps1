# Deploy mot lenh cho stack payment-gateway-ci (phuong an CI/CD thay the da duoc thay dong y).
#
# Thu tu: kiem tra cong cu + account -> unit test -> build layer (neu thieu) -> sam validate
#         -> sam deploy -> doc output stack -> reset vi -> smoke test -> reset vi.
# Buoc nao loi thi dung ngay, khong chay buoc sau (test fail thi KHONG deploy).
#
# Cach chay (tu thu muc goc repo, Learner Lab dang bat, credentials da nap vao ~/.aws/credentials):
#     powershell -ExecutionPolicy Bypass -File scripts\deploy.ps1
#
# Thong bao viet khong dau de chay dung tren ca Windows PowerShell 5.1 va PowerShell 7.

param(
    [string]$StackName = "payment-gateway-ci",
    [string]$ExpectedAccount = "771378210330"
)

$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"                                  # Python in tieng Viet khi bi chuyen huong output
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$root = Split-Path -Parent $PSScriptRoot             # scripts\ -> thu muc goc repo
Set-Location $root
$started = Get-Date

function Step($number, $title) {
    Write-Host ""
    Write-Host "[$number/8] $title" -ForegroundColor Cyan
}

function Fail($message) {
    Write-Host "DUNG: $message" -ForegroundColor Red
    exit 1
}

# Chay lenh ngoai (py, sam, aws) va dung neu exit code khac 0.
function Run($description, [scriptblock]$command) {
    & $command
    if ($LASTEXITCODE -ne 0) { Fail "$description (exit code $LASTEXITCODE)" }
}

function StackOutput($key) {
    $value = aws cloudformation describe-stacks --stack-name $StackName `
        --query "Stacks[0].Outputs[?OutputKey=='$key'].OutputValue" --output text
    if ($LASTEXITCODE -ne 0 -or -not $value -or $value -eq "None") { Fail "Khong doc duoc output $key" }
    return $value.Trim()
}

# 1. Cong cu va account
Step 1 "Kiem tra cong cu va account AWS"
foreach ($tool in @("py", "aws", "sam")) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { Fail "Chua cai '$tool'" }
}
$account = aws sts get-caller-identity --query Account --output text
if ($LASTEXITCODE -ne 0) { Fail "Credentials khong hop le hoac da het han (Start Lab va dan lai AWS Details)" }
if ($account.Trim() -ne $ExpectedAccount) { Fail "Dang o account $account, khong phai $ExpectedAccount" }
Write-Host "Account: $account | Region: us-east-1 | Stack: $StackName"

# 2. Unit test: fail thi khong deploy
Step 2 "Chay unit test"
Run "Unit test that bai, huy deploy" { py -m pytest -q tests/unit }

# 3. Layer PyJWT (zip khong nam tren Git)
Step 3 "Kiem tra layer PyJWT"
$zip = Join-Path $root "layers\pyjwt\pg-pyjwt.zip"
if (Test-Path $zip) {
    Write-Host "Da co $zip"
} else {
    Run "Build layer that bai" { powershell -ExecutionPolicy Bypass -File (Join-Path $root "layers\pyjwt\build_layer.ps1") }
}

# 4-5. Validate va deploy (samconfig.toml nam trong infra\)
Step 4 "sam validate --lint"
Push-Location (Join-Path $root "infra")
try {
    Run "Template khong hop le" { sam validate --lint }

    Step 5 "sam deploy"
    Run "sam deploy that bai" { sam deploy }
} finally {
    Pop-Location
}

# 6. Doc output stack, nap bien moi truong cho smoke test (khong in khoa)
Step 6 "Doc output cua stack"
$env:API_URL = StackOutput "ApiUrl"
$walletsTable = StackOutput "WalletsTableName"
$secretArn = StackOutput "JwtSecretArn"
$env:JWT_SECRET = aws secretsmanager get-secret-value --secret-id $secretArn --query SecretString --output text
if ($LASTEXITCODE -ne 0 -or -not $env:JWT_SECRET) { Fail "Khong doc duoc khoa JWT tu Secrets Manager" }
Write-Host "ApiUrl: $env:API_URL"
Write-Host "Bang vi: $walletsTable | Do dai khoa: $($env:JWT_SECRET.Length)"

# 7. Smoke test tren so du chuan
Step 7 "Reset vi va chay smoke test"
Run "Reset vi that bai" { py scripts/seed_wallets.py --table $walletsTable --reset }
$smoke = py scripts/smoke_api.py
$smokeExit = $LASTEXITCODE
$smoke | ForEach-Object { Write-Host $_ }
$summary = $smoke | Select-String -Pattern '^(\d+)/(\d+) PASS$' | Select-Object -Last 1
if ($smokeExit -ne 0 -or -not $summary -or
    $summary.Matches[0].Groups[1].Value -ne $summary.Matches[0].Groups[2].Value) {
    Fail "Smoke test khong dat"
}

# 8. Tra so du ve ban dau cho lan test sau
Step 8 "Reset vi sau smoke test"
Run "Reset vi that bai" { py scripts/seed_wallets.py --table $walletsTable --reset }

Remove-Item Env:JWT_SECRET
$minutes = [math]::Round(((Get-Date) - $started).TotalMinutes, 1)
Write-Host ""
Write-Host "HOAN TAT: test PASS, stack $StackName da deploy, smoke $($summary.Matches[0].Value) ($minutes phut)" -ForegroundColor Green
