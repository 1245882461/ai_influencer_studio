param(
    [Parameter(Mandatory = $true)]
    [string]$Type,

    [Parameter(Mandatory = $true)]
    [string]$Scope,

    [Parameter(Mandatory = $true)]
    [string]$Summary,

    [Parameter(Mandatory = $false)]
    [string]$Verify = "未提供"
)

$docPath = "G:\AI\project\PROJECT_PROGRESS.md"
if (-not (Test-Path $docPath)) {
    throw "Progress document not found: $docPath"
}

$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm"
$newLine = "- $timestamp | $Type | $Scope | $Summary | $Verify"
$content = Get-Content -Raw -Encoding utf8 $docPath

if ($content -notmatch "## 更新日志") {
    throw "Section '## 更新日志' not found in PROJECT_PROGRESS.md"
}

$insertAnchor = "## 更新日志"
$updated = $content -replace [regex]::Escape($insertAnchor), "$insertAnchor`r`n`r`n$newLine"
$updated = $updated -replace "最后更新：.*", "最后更新：$timestamp（Asia/Shanghai）"

[System.IO.File]::WriteAllText($docPath, $updated, [System.Text.UTF8Encoding]::new($false))
Write-Output "Appended progress log: $newLine"