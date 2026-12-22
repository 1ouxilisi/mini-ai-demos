# 一键启动三个 demo。关闭窗口即停止全部服务。
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

$jobs = @(
    @{ dir = "rag-demo";   port = 8101; title = "RAG" },
    @{ dir = "agent-demo"; port = 8102; title = "Agent" },
    @{ dir = "inbox-demo"; port = 8103; title = "Inbox" }
)

foreach ($j in $jobs) {
    Start-Process python -ArgumentList "app.py" -WorkingDirectory (Join-Path $root $j.dir) -WindowStyle Hidden
    Write-Host ("started {0} on http://127.0.0.1:{1}" -f $j.title, $j.port)
}

Start-Sleep -Seconds 3
Start-Process "http://127.0.0.1:8101"
Start-Process "http://127.0.0.1:8102"
Start-Process "http://127.0.0.1:8103"

Write-Host ""
Write-Host "三个服务已在后台运行。要停止："
Write-Host "  Get-Process python | Where-Object { `$_.Path -like '*python*' } | Stop-Process"
Write-Host "（或者直接重启电脑 / 在任务管理器里结束 python 进程）"
