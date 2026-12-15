# Read a length-prefixed PNG stream from the host guard, return only notice flags.
# Works with inbox Windows PowerShell 5.1 and the Simplified Chinese OCR language pack.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Foundation,ContentType=WindowsRuntime]
$waitMethod = [System.WindowsRuntimeSystemExtensions].GetMethods() |
    Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation' + [char]96 + '1' } |
    Select-Object -First 1
function Wait-NoticeResult($Operation, [Type]$Type) {
    $task = $waitMethod.MakeGenericMethod($Type).Invoke($null, @($Operation))
    if (!$task.Wait(4000)) { throw 'OCR timeout' }
    return $task.Result
}
$lang = [Windows.Globalization.Language]::new('zh-Hans-CN')
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
if (!$engine) { throw 'Chinese OCR is unavailable' }
$reader = [IO.BinaryReader]::new([Console]::OpenStandardInput())
[Console]::WriteLine('ready')
while ($true) {
    $length = $reader.ReadInt32()
    if ($length -eq 0) { break }
    if ($length -gt 10000000 -or $length -lt 1) { throw 'Unexpected image length' }
    $stream = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
    $writer = [Windows.Storage.Streams.DataWriter]::new($stream)
    $writer.WriteBytes($reader.ReadBytes($length))
    $null = Wait-NoticeResult $writer.StoreAsync() ([uint32])
    $null = $writer.DetachStream()
    $writer.Dispose()
    $stream.Seek(0)
    $decoder = Wait-NoticeResult ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Wait-NoticeResult $decoder.GetSoftwareBitmapAsync() ([Windows.Graphics.Imaging.SoftwareBitmap])
    $result = Wait-NoticeResult $engine.RecognizeAsync($bitmap) ([Windows.Media.Ocr.OcrResult])
    $value = $result.Text -replace '\s',''
    $bitmap.Dispose()
    $stream.Dispose()
    if ($value -match '\u5c01(\u7981|\u505c|\u53f7|\u9501|\u798f)|\u7981\u6b62\u767b\u5f55|\u9650\u5236\u767b\u5f55|\u8fdd\u89c4|\u5916\u6302|\u5904\u7f5a|\u6682\u505c\u670d\u52a1|banned|suspended') {
        [Console]::WriteLine('review')
    } else {
        [Console]::WriteLine('checked '+$value.Length)
    }
}
