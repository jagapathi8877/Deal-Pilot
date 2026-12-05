param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('DEEPGRAM_API_KEY','GROQ_API_KEY','TELEGRAM_CUSTOMER_BOT_TOKEN','TELEGRAM_OWNER_BOT_TOKEN','DATABASE_URL','SUPABASE_SECRET_KEY','RAZORPAY_KEY_ID','RAZORPAY_KEY_SECRET','RAZORPAY_WEBHOOK_SECRET','WAHA_API_KEY','WAHA_WEBHOOK_HMAC_SECRET')]
    [string]$Name
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$projectRoot = Split-Path -Parent $PSScriptRoot
$privateFile = Join-Path $projectRoot '.env.local'
$templateFile = Join-Path $projectRoot '.env.example'
$statusFile = Join-Path $projectRoot ('SETUP\credential-entry-' + $Name + '.json')
$form = New-Object System.Windows.Forms.Form
$form.Text = 'DealPilot private credential entry'
$form.Size = New-Object System.Drawing.Size(580,230)
$form.StartPosition = 'CenterScreen'
$form.TopMost = $true
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$label = New-Object System.Windows.Forms.Label
$label.Text = "Enter $Name below. It is saved in project configuration and is not sent to chat."
$label.Location = New-Object System.Drawing.Point(18,18)
$label.Size = New-Object System.Drawing.Size(530,42)
$form.Controls.Add($label)
$box = New-Object System.Windows.Forms.TextBox
$box.Location = New-Object System.Drawing.Point(18,67)
$box.Size = New-Object System.Drawing.Size(525,28)
$box.UseSystemPasswordChar = $true
$form.Controls.Add($box)
$save = New-Object System.Windows.Forms.Button
$save.Text = 'Save locally'
$save.Location = New-Object System.Drawing.Point(315,123)
$save.Size = New-Object System.Drawing.Size(110,32)
$cancel = New-Object System.Windows.Forms.Button
$cancel.Text = 'Cancel'
$cancel.Location = New-Object System.Drawing.Point(435,123)
$cancel.Size = New-Object System.Drawing.Size(110,32)
$form.Controls.AddRange(@($save,$cancel))
$form.AcceptButton = $save
$form.CancelButton = $cancel
$cancel.Add_Click({
    @{name=$Name;status='cancelled'} | ConvertTo-Json | Set-Content -LiteralPath $statusFile -Encoding UTF8
    $form.Close()
})
$save.Add_Click({
    $credentialText = $box.Text.Trim()
    if ([string]::IsNullOrWhiteSpace($credentialText) -or $credentialText.Contains("`r") -or $credentialText.Contains("`n")) {
        [System.Windows.Forms.MessageBox]::Show('Enter a non-empty single-line value.','DealPilot') | Out-Null
        return
    }
    if ($Name -eq 'RAZORPAY_KEY_ID' -and -not $credentialText.StartsWith('rzp_test_')) {
        [System.Windows.Forms.MessageBox]::Show('Use a Razorpay Test Mode key only.','DealPilot') | Out-Null
        return
    }
    $sourceFile = if (Test-Path -LiteralPath $privateFile) {$privateFile} else {$templateFile}
    $lines = [System.Collections.Generic.List[string]]::new()
    foreach ($line in [System.IO.File]::ReadAllLines($sourceFile)) {
        if (-not $line.StartsWith($Name + '=')) {$lines.Add($line)}
    }
    $encoded = ConvertTo-Json -InputObject $credentialText -Compress
    $lines.Add($Name + '=' + $encoded)
    $temporaryFile = $privateFile + '.tmp'
    [System.IO.File]::WriteAllLines($temporaryFile,$lines,[System.Text.UTF8Encoding]::new($false))
    Move-Item -LiteralPath $temporaryFile -Destination $privateFile -Force
    @{name=$Name;status='saved';value_displayed=$false} | ConvertTo-Json | Set-Content -LiteralPath $statusFile -Encoding UTF8
    $box.Clear()
    $credentialText = $null
    $form.Close()
})
[void]$form.ShowDialog()
$form.Dispose()
