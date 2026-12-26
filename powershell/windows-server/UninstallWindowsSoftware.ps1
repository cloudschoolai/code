#Requires -Version 5.1
<#
.SYNOPSIS
  Uninstalls one MSI product from the Windows machines listed in a CSV file.
.DESCRIPTION
  For each machine the script looks for the product by its exact name, uninstalls it silently without a restart
  and checks that it is gone. A problem on one machine is reported and the script continues with the next one.
  Products that were not installed with an MSI package are reported and left alone.

  Run it as a user who is an administrator on the machines. PowerShell remoting must be enabled on them.
  Uninstalling can remove settings and data of the product. Start with -WhatIf, then with one test machine.
.PARAMETER ProductName
  The exact name the product shows in "Installed apps". Wildcards are not accepted.
.PARAMETER ComputerListPath
  CSV file with the column "Servers", one machine per row. See Servers-DEMO-ONLY.csv.
.PARAMETER LogPath
  CSV file for the results. By default a new file in the current folder.
.EXAMPLE
  .\UninstallWindowsSoftware.ps1 -ProductName '7-Zip 24.09 (x64 edition)' -ComputerListPath .\Servers.csv -WhatIf
  Shows what would happen and removes nothing.
.OUTPUTS
  One result per machine: Computer, Status, Detail.
.NOTES
  Rewritten in December 2026. Checked with simulated machines, not yet on real Windows machines.
#>
[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param (
    [Parameter(Mandatory)] [ValidateNotNullOrEmpty()] [string] $ProductName,
    [Parameter(Mandatory)] [ValidateScript({ Test-Path -LiteralPath $_ -PathType Leaf })] [string] $ComputerListPath,
    [string] $LogPath = (Join-Path (Get-Location) ('UninstallWindowsSoftware_{0:yyyyMMdd_HHmmss}.csv' -f (Get-Date)))
)

$ErrorActionPreference = 'Stop'

# Runs on the remote machine. Reads the registry, because Win32_Product is slow and can start repairs.
$findProduct = {
    param ($Name)
    $keys = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
            'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
    Get-ItemProperty -Path $keys -ErrorAction SilentlyContinue |
        Where-Object { $_.DisplayName -eq $Name } |
        Select-Object DisplayName, DisplayVersion, WindowsInstaller, @{ Name = 'ProductCode'; Expression = { $_.PSChildName } }
}

$uninstallMsi = {
    param ($ProductCode)
    (Start-Process -FilePath msiexec.exe -ArgumentList "/x $ProductCode /qn /norestart" -Wait -PassThru).ExitCode
}

$computers = @(Import-Csv -LiteralPath $ComputerListPath | ForEach-Object { "$($_.Servers)".Trim() } | Where-Object { $_ } | Select-Object -Unique)
if (-not $computers) { throw "No machines found. The CSV file needs a column named 'Servers'." }

$results = foreach ($computer in $computers) {
    $session = $null
    $status = 'Failed'
    $detail = ''
    try {
        $session = New-PSSession -ComputerName $computer
        $found = @(Invoke-Command -Session $session -ScriptBlock $findProduct -ArgumentList $ProductName)
        if (-not $found) {
            $status = 'Skipped'
            $detail = 'Not installed'
        }
        elseif ($found.Count -gt 1) {
            $detail = "Found $($found.Count) products with this name. Uninstall them by hand."
        }
        elseif ($found[0].WindowsInstaller -ne 1 -or $found[0].ProductCode -notmatch '^\{[0-9A-Fa-f-]{36}\}$') {
            $detail = 'Not installed with an MSI package. Use its own uninstaller.'
        }
        elseif (-not $PSCmdlet.ShouldProcess($computer, "Uninstall $ProductName $($found[0].DisplayVersion)")) {
            $status = 'Skipped'
            $detail = 'Not confirmed, or -WhatIf'
        }
        else {
            $code = Invoke-Command -Session $session -ScriptBlock $uninstallMsi -ArgumentList $found[0].ProductCode
            if ($code -notin 0, 3010, 1641) {
                $detail = "msiexec returned $code"
            }
            elseif (Invoke-Command -Session $session -ScriptBlock $findProduct -ArgumentList $ProductName) {
                $detail = "msiexec returned $code, but the product is still listed as installed"
            }
            else {
                $status = 'Uninstalled'
                if ($code -ne 0) { $detail = 'Restart needed' }
            }
        }
    }
    catch {
        $status = 'Failed'
        $detail = $_.Exception.Message
    }
    finally {
        if ($session) { Remove-PSSession -Session $session }
    }
    [pscustomobject]@{ Computer = $computer; Status = $status; Detail = $detail }
}

$results | Export-Csv -LiteralPath $LogPath -NoTypeInformation -Encoding UTF8 -WhatIf:$false -Confirm:$false
$results
