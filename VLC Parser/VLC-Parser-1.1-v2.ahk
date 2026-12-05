;@Ahk2Exe-SetCopyright    Dobbelina
;@Ahk2Exe-SetDescription  VLC player Parser
;@Ahk2Exe-SetFileVersion   1.1.0.0
;@Ahk2Exe-SetProductName   VLCParser.exe
;@Ahk2Exe-SetProductVersion   1.1.0.0

#Requires AutoHotkey v2.0
#SingleInstance Force
SetWorkingDir(A_ScriptDir)

if (A_Args.Length < 1)
    ExitApp()

Incoming := A_Args[1]

; Split the URL from the Kodi pipe (|) parameters BEFORE decoding
Parts := StrSplit(Incoming, "|", , 2)
RawLink := UrlDecode(Parts[1])
Link := '"' . StrReplace(RawLink, '"', '\"') . '"'

Uagent  := ""
Referer := ""

if (Parts.Length > 1) {
    Headers := Parts[2]

    if RegExMatch(Headers, "(?i)(?:^|&)user-agent=([^&]*)", &Uagent0) {
        CleanUA := StrReplace(UrlDecode(Uagent0[1]), '"', '\"')
        Uagent := ' :http-user-agent="' . CleanUA . '"'
    }

    if RegExMatch(Headers, "(?i)(?:^|&)referer=([^&]*)", &Referer0) {
        CleanRef := StrReplace(UrlDecode(Referer0[1]), '"', '\"')
        Referer := ' :http-referrer="' . CleanRef . '"'
    }
}

; Place Link FIRST, followed by item options
Cmd := "vlc.exe " . Link . Uagent . Referer

A_Clipboard := Cmd
Run(Cmd)

ExitApp()

UrlDecode(str) {
    str := StrReplace(str, "+", " ") ; Handle '+' as space if present
    pos := 1
    while (pos := RegExMatch(str, "i)(?:%[\da-f]{2})+", &m, pos)) {
        bytes := StrLen(m[0]) // 3
        buf := Buffer(bytes, 0)
        Loop bytes {
            hex := SubStr(m[0], (A_Index - 1) * 3 + 2, 2)
            NumPut("UChar", Integer("0x" . hex), buf, A_Index - 1)
        }
        decoded := StrGet(buf, bytes, "UTF-8")
        str := SubStr(str, 1, pos - 1) . decoded . SubStr(str, pos + StrLen(m[0]))
        pos += StrLen(decoded)
    }
    return str
}
