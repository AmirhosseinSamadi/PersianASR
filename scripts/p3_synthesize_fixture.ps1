$ErrorActionPreference = 'Stop'
$root = Join-Path (Split-Path $PSScriptRoot -Parent) 'outputs/p3-speakers-approved/speech-fixture'
New-Item -ItemType Directory -Force -Path $root | Out-Null
foreach ($name in @('DAVID', 'ZIRA')) {
    $target = Join-Path $root ($name + '.wav')
    if (Test-Path -LiteralPath $target) {
        continue
    }
    $speaker = New-Object -ComObject SAPI.SpVoice
    $token = New-Object -ComObject SAPI.SpObjectToken
    $token.SetId("HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech\Voices\Tokens\TTS_MS_EN-US_${name}_11.0")
    $speaker.Voice = $token
    $stream = New-Object -ComObject SAPI.SpFileStream
    $format = New-Object -ComObject SAPI.SpAudioFormat
    $format.Type = 18
    $stream.Format = $format
    $stream.Open($target, 3)
    try {
        $speaker.AudioOutputStream = $stream
        $speaker.Speak('We discussed the test schedule. The team will review the map on Monday. We need to check the second recording before publishing the report.') | Out-Null
    } finally {
        $stream.Close()
    }
}
