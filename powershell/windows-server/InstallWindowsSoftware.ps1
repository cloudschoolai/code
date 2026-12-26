#Requires -Version 5.1
<#
.SYNOPSIS
  Installs one MSI package on the Windows machines listed in a CSV file.
.DESCRIPTION
  For each machine the script checks whether the product is already installed, copies the MSI file to it,
  installs it silently without a restart, checks the result and removes the copy.
  A problem on one machine is reported and the script continues with the next one.

  Run it as a user who is an administrator on the machines. PowerShell remoting must be enabled on them.
  Start with -WhatIf, then with one test machine.
.PARAMETER Path
  The MSI file to install.
.PARAMETER ProductName
  The exact name the product shows in "Installed apps" after the installation.
.PARAMETER ComputerListPath
  CSV file with the column "Servers", one machine per row. See Servers-DEMO-ONLY.csv.
.PARAMETER LogPath
  CSV file for the results. By default a new file in the current folder.
.EXAMPLE
  .\InstallWindowsSoftware.ps1 -Path .\7z.msi -ProductName '7-Zip 24.09 (x64 edition)' -ComputerListPath .\Servers.csv -WhatIf
  Shows what would happen and installs nothing.
.OUTPUTS
  One result per machine: Computer, Status, Detail.
.NOTES
  Rewritten in December 2026. Checked with simulated machines, not yet on real Windows machines.
#>
[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param (
    [Parameter(Mandatory)] [ValidatePattern('\.msi$')] [ValidateScript({ Test-Path -LiteralPath $_ -PathType Leaf })] [string] $Path,
    [Parameter(Mandatory)] [ValidateNotNullOrEmpty()] [string] $ProductName,
    [Parameter(Mandatory)] [ValidateScript({ Test-Path -LiteralPath $_ -PathType Leaf })] [string] $ComputerListPath,
    [string] $LogPath = (Join-Path (Get-Location) ('InstallWindowsSoftware_{0:yyyyMMdd_HHmmss}.csv' -f (Get-Date)))
)

$ErrorActionPreference = 'Stop'

# Runs on the remote machine. Reads the registry, because Win32_Product is slow and can start repairs.
$findProduct = {
    param ($Name)
    $keys = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
            'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
    Get-ItemProperty -Path $keys -ErrorAction SilentlyContinue |
        Where-Object { $_.DisplayName -eq $Name } |
        Select-Object DisplayName, DisplayVersion
}

$installMsi = {
    param ($File)
    (Start-Process -FilePath msiexec.exe -ArgumentList "/i `"$File`" /qn /norestart" -Wait -PassThru).ExitCode
}

$computers = @(Import-Csv -LiteralPath $ComputerListPath | ForEach-Object { "$($_.Servers)".Trim() } | Where-Object { $_ } | Select-Object -Unique)
if (-not $computers) { throw "No machines found. The CSV file needs a column named 'Servers'." }

$results = foreach ($computer in $computers) {
    $session = $null
    $remoteFolder = $null
    $status = 'Failed'
    $detail = ''
    try {
        $session = New-PSSession -ComputerName $computer
        $found = @(Invoke-Command -Session $session -ScriptBlock $findProduct -ArgumentList $ProductName)
        if ($found) {
            $status = 'Skipped'
            $detail = "Already installed, version $($found[0].DisplayVersion)"
        }
        elseif (-not $PSCmdlet.ShouldProcess($computer, "Install $ProductName")) {
            $status = 'Skipped'
            $detail = 'Not confirmed, or -WhatIf'
        }
        else {
            $remoteFolder = Invoke-Command -Session $session -ScriptBlock {
                $folder = Join-Path $env:TEMP ([guid]::NewGuid())
                (New-Item -Path $folder -ItemType Directory).FullName
            }
            Copy-Item -LiteralPath $Path -Destination $remoteFolder -ToSession $session
            $file = $remoteFolder + '\' + (Split-Path -Path $Path -Leaf)
            $code = Invoke-Command -Session $session -ScriptBlock $installMsi -ArgumentList $file
            if ($code -notin 0, 3010, 1641) {
                $detail = "msiexec returned $code"
            }
            elseif (-not (Invoke-Command -Session $session -ScriptBlock $findProduct -ArgumentList $ProductName)) {
                $detail = "msiexec returned $code, but '$ProductName' is not in the list of installed products. Check the name."
            }
            else {
                $status = 'Installed'
                if ($code -ne 0) { $detail = 'Restart needed' }
            }
        }
    }
    catch {
        $status = 'Failed'
        $detail = $_.Exception.Message
    }
    finally {
        if ($session) {
            if ($remoteFolder) {
                Invoke-Command -Session $session -ErrorAction SilentlyContinue -ArgumentList $remoteFolder -ScriptBlock {
                    param ($Folder) Remove-Item -LiteralPath $Folder -Recurse -Force -ErrorAction SilentlyContinue
                }
            }
            Remove-PSSession -Session $session
        }
    }
    [pscustomobject]@{ Computer = $computer; Status = $status; Detail = $detail }
}

$results | Export-Csv -LiteralPath $LogPath -NoTypeInformation -Encoding UTF8 -WhatIf:$false -Confirm:$false
$results
