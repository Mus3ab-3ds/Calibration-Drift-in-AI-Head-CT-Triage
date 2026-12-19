$ppt = New-Object -ComObject PowerPoint.Application
$pres = $ppt.Presentations.Open('D:\Calibration_Drift_ISEF\deck\deck.pptx', $true, $false, $false)
"slides: " + $pres.Slides.Count
foreach($s in $pres.Slides){ "slide $($s.SlideIndex) transition effect: $($s.SlideShowTransition.EntryEffect) notes chars: $($s.NotesPage.Shapes.Placeholders(2).TextFrame.TextRange.Text.Length)" }
$pres.SaveAs('D:\Calibration_Drift_ISEF\deck\build\deck_from_pptx.pdf', 32)
$pres.Close(); $ppt.Quit()
