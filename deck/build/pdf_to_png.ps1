Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Data.Pdf.PdfDocument,Windows.Data.Pdf,ContentType=WindowsRuntime]
$null=[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null=[Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]
$asTask=([System.WindowsRuntimeSystemExtensions].GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function Await($op,$t){$m=$asTask.MakeGenericMethod($t);$tk=$m.Invoke($null,@($op));$tk.Wait()|Out-Null;$tk.Result}
$f=Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync('D:\Calibration_Drift_ISEF\deck\deck.pdf')) ([Windows.Storage.StorageFile])
$d=Await ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($f)) ([Windows.Data.Pdf.PdfDocument])
"pages: $($d.PageCount)"
for($i=0;$i -lt $d.PageCount;$i++){
 $p=$d.GetPage($i)
 $s=New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
 $o=New-Object Windows.Data.Pdf.PdfPageRenderOptions
 $o.DestinationWidth=1920;$o.DestinationHeight=1080
 $a=$p.RenderToStreamAsync($s,$o); $t=([System.WindowsRuntimeSystemExtensions].GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction'})[0].Invoke($null,@($a));$t.Wait()|Out-Null
 $fs=[IO.File]::Create("D:\Calibration_Drift_ISEF\deck\build\shots\pdf_$($i+1).png")
 $s.Seek(0);[System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($s).CopyTo($fs);$fs.Close()
 "page $($i+1) size $($p.Size.Width)x$($p.Size.Height)"
}
