param([int]$Port = 8777)

# Minimal static file server. Uses .NET TcpListener only:
# no Python / Node required, no admin rights required.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

$mime = @{
    '.html' = 'text/html; charset=utf-8'
    '.htm'  = 'text/html; charset=utf-8'
    '.js'   = 'text/javascript; charset=utf-8'
    '.mjs'  = 'text/javascript; charset=utf-8'
    '.css'  = 'text/css; charset=utf-8'
    '.json' = 'application/json; charset=utf-8'
    '.wasm' = 'application/wasm'
    '.task' = 'application/octet-stream'
    '.woff2' = 'font/woff2'
    '.woff' = 'font/woff'
    '.png'  = 'image/png'
    '.jpg'  = 'image/jpeg'
    '.jpeg' = 'image/jpeg'
    '.svg'  = 'image/svg+xml'
    '.ico'  = 'image/x-icon'
    '.mp3'  = 'audio/mpeg'
    '.txt'  = 'text/plain; charset=utf-8'
}

$listener = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, $Port)
$listener.Start()

Write-Host ""
Write-Host "  Christmas Tree - local server running" -ForegroundColor Cyan
Write-Host "  Menu    : http://127.0.0.1:$Port/             (all versions)" -ForegroundColor Gray
Write-Host "  Gold    : http://127.0.0.1:$Port/dream-gold.html" -ForegroundColor Gray
Write-Host "  Dream   : http://127.0.0.1:$Port/dream.html" -ForegroundColor Gray
Write-Host "  Classic : http://127.0.0.1:$Port/classic.html" -ForegroundColor Gray
Write-Host "  Ice     : http://127.0.0.1:$Port/ice.html" -ForegroundColor Gray
Write-Host "  Close this window to stop the server." -ForegroundColor DarkGray
Write-Host ""

function Send-Response($stream, $status, $contentType, [byte[]]$body, [bool]$isHead) {
    $head = "HTTP/1.1 $status`r`nContent-Type: $contentType`r`nContent-Length: $($body.Length)`r`nCache-Control: no-cache`r`nConnection: close`r`n`r`n"
    $hb = [System.Text.Encoding]::ASCII.GetBytes($head)
    $stream.Write($hb, 0, $hb.Length)
    if (-not $isHead -and $body.Length -gt 0) { $stream.Write($body, 0, $body.Length) }
    $stream.Flush()
}

while ($true) {
    $client = $listener.AcceptTcpClient()
    try {
        $stream = $client.GetStream()
        $stream.ReadTimeout = 5000
        $stream.WriteTimeout = 15000

        $reader = New-Object System.IO.StreamReader($stream, [System.Text.Encoding]::ASCII, $false, 4096, $true)
        $requestLine = $reader.ReadLine()
        if ([string]::IsNullOrWhiteSpace($requestLine)) { $client.Close(); continue }
        while ($true) {
            $l = $reader.ReadLine()
            if ($null -eq $l -or $l -eq '') { break }
        }

        $parts = $requestLine.Split(' ')
        if ($parts.Length -lt 2) { $client.Close(); continue }
        $method = $parts[0]
        $isHead = ($method -eq 'HEAD')

        $rawPath = $parts[1].Split('?')[0]
        $rawPath = [System.Uri]::UnescapeDataString($rawPath)
        if ($rawPath -eq '/' -or $rawPath -eq '') { $rawPath = '/index.html' }
        if ($rawPath.StartsWith('/')) { $rawPath = $rawPath.Substring(1) }

        $full = Join-Path $root ($rawPath -replace '/', '\')
        $full = [System.IO.Path]::GetFullPath($full)

        if ($full.StartsWith([System.IO.Path]::GetFullPath($root)) -and (Test-Path -LiteralPath $full -PathType Leaf)) {
            $bytes = [System.IO.File]::ReadAllBytes($full)
            $ext = [System.IO.Path]::GetExtension($full).ToLower()
            $ct = if ($mime.ContainsKey($ext)) { $mime[$ext] } else { 'application/octet-stream' }
            Send-Response $stream '200 OK' $ct $bytes $isHead
        } else {
            $msg = [System.Text.Encoding]::UTF8.GetBytes("404 Not Found: $rawPath")
            Send-Response $stream '404 Not Found' 'text/plain; charset=utf-8' $msg $isHead
        }
    } catch {
        # one bad request should not kill the server
    } finally {
        try { $client.Close() } catch {}
    }
}
