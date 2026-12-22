sub init()
    m.top.functionName = "loadPlaylist"
end sub

sub loadPlaylist()
    xfer = CreateObject("roUrlTransfer")
    xfer.SetCertificatesFile("common:/certs/ca-bundle.crt")
    xfer.InitClientCertificates()
    xfer.SetUrl(m.top.url)
    raw = xfer.GetToString()

    ' Nome = texto depois da primeira vírgula fora das aspas
    titleRe = CreateObject("roRegex", "^#EXTINF:[^,""]*(?:""[^""]*""[^,""]*)*,(.*)$", "")
    groupRe = CreateObject("roRegex", "group-title=""([^""]*)""", "i")

    content = CreateObject("roSGNode", "ContentNode")
    title = ""
    group = ""
    for each rawLine in raw.Split(chr(10))
        text = rawLine.Trim()
        if text.Left(7) = "#EXTINF"
            found = titleRe.Match(text)
            if found.Count() > 1 then title = found[1].Trim()
            found = groupRe.Match(text)
            if found.Count() > 1 then group = found[1]
        else if text <> "" and text.Left(1) <> "#"
            if title = "" then title = "Canal " + (content.getChildCount() + 1).ToStr()
            item = content.createChild("ContentNode")
            item.title = title
            item.url = text
            item.description = group
            title = ""
            group = ""
        end if
    end for
    m.top.content = content
end sub
