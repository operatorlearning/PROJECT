# AgentFlow 一键启动脚本
# 使用方法: 右键 -> 使用 PowerShell 运行

$ErrorActionPreference = "Continue"

Write-Host "=====================================" -ForegroundColor Cyan
Write-Host "    AgentFlow AI Agent 平台启动      " -ForegroundColor Cyan  
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host ""

# 设置工作目录
$rootDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# 查找 Node.js
$nodeExe = "node"
if (-not (Get-Command "node" -ErrorAction SilentlyContinue)) {
    # 尝试 conda 包中的 node
    $condaNode = Get-ChildItem "D:\condan\pkgs" -Filter "nodejs-*" -Directory -ErrorAction SilentlyContinue | 
                  Sort-Object Name -Descending | Select-Object -First 1
    if ($condaNode) {
        $env:PATH = "$($condaNode.FullName);$env:PATH"
        Write-Host "✅ 找到 Node.js: $($condaNode.FullName)" -ForegroundColor Green
    } else {
        Write-Host "❌ 未找到 Node.js，请安装: https://nodejs.org" -ForegroundColor Red
        Write-Host "   或运行: winget install OpenJS.NodeJS"
    }
}

# 启动后端
Write-Host "" 
Write-Host "🚀 启动后端 (FastAPI)..." -ForegroundColor Yellow
$backendProcess = Start-Process -FilePath "python" -ArgumentList "run.py" `
    -WorkingDirectory $rootDir -WindowStyle Normal -PassThru
Write-Host "   后端 PID: $($backendProcess.Id)" -ForegroundColor Gray

Start-Sleep -Seconds 2

# 安装前端依赖（如果需要）
if (-not (Test-Path "$rootDir\node_modules")) {
    Write-Host ""
    Write-Host "📦 安装前端依赖 (首次运行)..." -ForegroundColor Yellow
    Push-Location $rootDir
    npm install
    Pop-Location
}

# 启动前端
Write-Host ""
Write-Host "🚀 启动前端 (Vite)..." -ForegroundColor Yellow
$frontendJob = Start-Job -ScriptBlock {
    param($root, $node)
    $env:PATH = "$node;$env:PATH"
    Set-Location $root
    npm run dev 2>&1
} -ArgumentList $rootDir, (Split-Path (Get-Command node -ErrorAction SilentlyContinue).Source -Parent)
Write-Host "   前端 Job ID: $($frontendJob.Id)" -ForegroundColor Gray

Start-Sleep -Seconds 3

Write-Host ""
Write-Host "=====================================" -ForegroundColor Green
Write-Host " ✅ AgentFlow 启动成功！"              -ForegroundColor Green
Write-Host "=====================================" -ForegroundColor Green
Write-Host ""
Write-Host "  前端地址: http://localhost:5173" -ForegroundColor Cyan
Write-Host "  后端地址: http://localhost:8000" -ForegroundColor Cyan
Write-Host "  API 文档: http://localhost:8000/docs" -ForegroundColor Cyan
Write-Host ""
Write-Host "  ⚠️  请在 .env 文件中配置 OPENAI_API_KEY" -ForegroundColor Yellow
Write-Host ""

# 打开浏览器
Start-Process "http://localhost:5173"
