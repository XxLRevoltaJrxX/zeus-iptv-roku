sub init()
    ' Endereço da sua lista M3U
    m.playlistUrl = "https://raw.githubusercontent.com/XxLRevoltaJrxX/zeus-iptv-roku/refs/heads/main/lista_limpa.m3u"

    for each id in ["channelList", "videoPlayer", "statusLabel", "nowPlayingTag", "nowPlayingTitle", "loadingBg", "loadingLabel", "banner", "bannerLabel", "bannerTimer"]
        m[id] = m.top.findNode(id)
    end for
    ' Tudo que some em tela cheia
    m.uiNodes = []
    for each id in ["sidebarBg", "sidebarDivider", "appTitle", "statusLabel", "headerDivider", "channelList", "videoFrame", "nowPlayingBg", "nowPlayingAccent", "nowPlayingTag", "nowPlayingTitle", "hintsLabel", "hintsLabel2"]
        m.uiNodes.Push(m.top.findNode(id))
    end for

    m.videoPlayer.SetCertificatesFile("common:/certs/ca-bundle.crt")
    m.videoPlayer.InitClientCertificates()
    m.channelList.observeField("itemSelected", "onChannelSelected")
    m.videoPlayer.observeField("state", "onVideoStateChanged")
    m.bannerTimer.observeField("fire", "hideBanner")

    m.fullscreen = false
    m.favoritesOnly = false
    m.playingUrl = ""
    m.playingList = invalid
    m.playingIndex = 0
    m.favorites = loadFavorites()

    m.loader = CreateObject("roSGNode", "M3ULoader")
    m.loader.url = m.playlistUrl
    m.loader.observeField("content", "onPlaylistLoaded")
    loadList()
    m.channelList.setFocus(true)
end sub

sub loadList()
    m.statusLabel.text = "Carregando lista..."
    m.loader.control = "RUN"
end sub

sub onPlaylistLoaded()
    if m.loader.content.getChildCount() = 0
        m.statusLabel.text = "Lista vazia ou sem conexão (Replay tenta de novo)"
        return
    end if
    refreshList(0)
end sub

sub refreshList(focusIndex as Integer)
    if m.loader.content = invalid then return
    content = CreateObject("roSGNode", "ContentNode")
    for each ch in m.loader.content.getChildren(-1, 0)
        isFav = m.favorites.DoesExist(ch.url)
        if isFav or not m.favoritesOnly
            item = content.createChild("ContentNode")
            item.url = ch.url
            item.description = ch.description
            item.shortDescriptionLine1 = ch.title
            if isFav then item.title = "★ " + ch.title else item.title = ch.title
        end if
    end for
    m.channelList.content = content

    total = content.getChildCount()
    if m.favoritesOnly and total = 0
        m.statusLabel.text = "Sem favoritos (* para voltar)"
    else if m.favoritesOnly
        m.statusLabel.text = "Favoritos • " + total.ToStr() + " canais"
    else
        m.statusLabel.text = "Todos • " + total.ToStr() + " canais"
    end if

    if focusIndex >= total then focusIndex = total - 1
    if focusIndex >= 0 then m.channelList.jumpToItem = focusIndex
end sub

sub onChannelSelected()
    index = m.channelList.itemSelected
    ch = m.channelList.content.getChild(index)
    if ch = invalid then return
    ' OK no canal que já está tocando abre a tela cheia
    if ch.url = m.playingUrl and m.videoPlayer.state <> "error"
        setFullscreen(true)
    else
        playChannel(m.channelList.content, index)
    end if
end sub

sub playChannel(list as Object, index as Integer)
    ch = list.getChild(index)
    m.playingList = list
    m.playingIndex = index
    m.playingUrl = ch.url

    m.nowPlayingTag.text = "ASSISTINDO AGORA"
    if ch.description <> "" and LCase(ch.description) <> "undefined" then m.nowPlayingTag.text = "ASSISTINDO AGORA • " + UCase(ch.description)
    m.nowPlayingTitle.text = ch.shortDescriptionLine1

    video = CreateObject("roSGNode", "ContentNode")
    video.title = ch.shortDescriptionLine1
    video.url = ch.url
    video.streamFormat = streamFormatFor(ch.url)

    m.videoPlayer.control = "stop"
    m.videoPlayer.content = video
    m.videoPlayer.control = "play"
    setLoading(true)
end sub

function streamFormatFor(url as String) as String
    path = LCase(url.Split("?")[0])
    if path.Right(4) = ".mp4" then return "mp4"
    if path.Right(4) = ".mkv" then return "mkv"
    if path.Right(4) = ".mpd" then return "dash"
    return "hls"
end function

sub zap(delta as Integer)
    if m.playingList = invalid then return
    total = m.playingList.getChildCount()
    index = (m.playingIndex + delta + total) mod total
    playChannel(m.playingList, index)
    showBanner()
end sub

sub showBanner()
    m.bannerLabel.text = m.nowPlayingTitle.text
    m.banner.visible = true
    m.bannerTimer.control = "stop"
    m.bannerTimer.control = "start"
end sub

sub hideBanner()
    m.banner.visible = false
end sub

sub setLoading(show as Boolean)
    m.loadingBg.visible = show
    m.loadingLabel.visible = show
end sub

sub onVideoStateChanged()
    state = m.videoPlayer.state
    if state = "buffering"
        setLoading(true)
    else
        setLoading(false)
    end if
    if state = "error"
        m.nowPlayingTitle.text = "Não foi possível abrir este canal."
        if m.fullscreen then showBanner()
    end if
end sub

sub setFullscreen(enable as Boolean)
    m.fullscreen = enable
    for each node in m.uiNodes
        node.visible = not enable
    end for
    if enable
        m.videoPlayer.translation = [0, 0]
        m.videoPlayer.width = 1920
        m.videoPlayer.height = 1080
        m.loadingBg.translation = [800, 505]
        m.loadingLabel.translation = [800, 505]
        m.videoPlayer.setFocus(true)
        showBanner()
    else
        hideBanner()
        m.videoPlayer.translation = [575, 130]
        m.videoPlayer.width = 1312
        m.videoPlayer.height = 738
        m.loadingBg.translation = [1071, 464]
        m.loadingLabel.translation = [1071, 464]
        m.channelList.setFocus(true)
    end if
end sub

' --- Favoritos ---
function loadFavorites() as Object
    favs = {}
    favs.SetModeCaseSensitive()
    reg = CreateObject("roRegistrySection", "MeuIPTV")
    if reg.Exists("favorites")
        raw = reg.Read("favorites")
        ' formato novo (JSON) ou o antigo (separado por |)
        if raw.Left(1) = "[" then urls = ParseJson(raw) else urls = raw.Split("|")
        if urls <> invalid
            for each u in urls
                if u <> "" then favs[u] = true
            end for
        end if
    end if
    return favs
end function

sub toggleFavorite()
    if m.channelList.content = invalid then return
    index = m.channelList.itemFocused
    ch = m.channelList.content.getChild(index)
    if ch = invalid then return
    if m.favorites.DoesExist(ch.url)
        m.favorites.Delete(ch.url)
    else
        m.favorites[ch.url] = true
    end if
    reg = CreateObject("roRegistrySection", "MeuIPTV")
    reg.Write("favorites", FormatJson(m.favorites.Keys()))
    reg.Flush()
    refreshList(index)
end sub

function onKeyEvent(key as String, press as Boolean) as Boolean
    if not press then return false

    if m.fullscreen
        if key = "back" or key = "left"
            setFullscreen(false)
        else if key = "up"
            zap(-1)
        else if key = "down"
            zap(1)
        else if key = "OK"
            showBanner()
        else
            return false
        end if
        return true
    end if

    if key = "right" and m.playingUrl <> ""
        setFullscreen(true)
    else if key = "play"
        toggleFavorite()
    else if key = "options"
        m.favoritesOnly = not m.favoritesOnly
        refreshList(0)
    else if key = "back" and m.favoritesOnly
        m.favoritesOnly = false
        refreshList(0)
    else if key = "replay"
        loadList()
    else
        return false
    end if
    return true
end function
