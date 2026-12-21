#requires -Version 7
<#
.SYNOPSIS
    Lists file system drives and warns when free space is low.
.EXAMPLE
    ./disk-report.ps1 -MinimumFreePercent 15
#>
param(
    [ValidateRange(1, 99)]
    [int]$MinimumFreePercent = 10
)

Get-PSDrive -PSProvider FileSystem |
    Where-Object { ($_.Used + $_.Free) -gt 0 } |
    ForEach-Object {
        $freePercent = [math]::Round(100 * $_.Free / ($_.Used + $_.Free), 1)
        [pscustomobject]@{
            Drive       = $_.Name
            FreeGB      = [math]::Round($_.Free / 1GB, 1)
            FreePercent = $freePercent
            Status      = if ($freePercent -lt $MinimumFreePercent) { 'LOW' } else { 'OK' }
        }
    }
