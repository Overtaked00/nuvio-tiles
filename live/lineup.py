# iGuani Live TV lineup: (number, name, category, [source names as they appear in nuvio_sports_networks], [EPG display names, best first])
# Numbers are FIXED (a number always means the same channel). 300s = networks (Detroit locals use their real channel: FOX 2 -> 302 ...).
LINEUP = [
 # ---- News 100s
 (101,"CBS News 24/7","News",["CBS News 24/7"],["CBS News National Stream","CBS News 24/7"]),
 (102,"NBC News NOW","News",["NBC News"],["NBC News NOW","NBC News Now"]),
 (103,"CNN","News",["CNN"],["CNN HD","CNN"]),
 (104,"FOX News","News",["FOX News"],["Fox News Channel HD","Fox News Channel"]),
 (105,"MSNBC","News",["MSNBC","MS NOW"],["MSNBC HD","MSNBC","MS NOW"]),
 (106,"CNBC","News",["CNBC"],["CNBC HD","CNBC"]),
 (107,"FOX Business","News",["FOX Business"],["Fox Business HD","Fox Business Network HD","Fox Business Network"]),
 (108,"HLN","News",["HLN"],["HLN HD","HLN"]),
 (109,"NewsNation","News",["NewsNation"],["NewsNation HD","NewsNation"]),
 (110,"Newsmax","News",["NewsMax TV","Newsmax"],["Newsmax TV HD","Newsmax HD","Newsmax TV","Newsmax"]),
 (111,"Scripps News","News",["Scripps News"],["Scripps News"]),
 (112,"The Weather Channel","News",["The Weather Channel"],["The Weather Channel HD","The Weather Channel"]),
 (113,"FOX Weather","News",["Fox Weather","FOX Weather Channel"],["FOX Weather","FOX Weather","Fox Weather"]),
 (114,"C-SPAN","News",["C SPAN"],["CSPAN","C-SPAN","CSPAN"]),
 (115,"C-SPAN 2","News",["C SPAN 2"],["CSPAN2","C-SPAN2","C-SPAN 2"]),
 (116,"AccuWeather","News",["AccuWeather"],["AccuWeather HD","AccuWeather Network","AccuWeather"]),
 (117,"ABC News Live","News",["ABC News Live"],["ABC News Live"]),
 (118,"LiveNOW from FOX","News",["LiveNOW from FOX"],["LiveNOW from FOX"]),
 # ---- Sports 200s
 (201,"ESPN","Sports",["ESPN"],["ESPN HD","ESPN"]),
 (202,"ESPN2","Sports",["ESPN 2","ESPN2"],["ESPN2 HD","ESPN2"]),
 (203,"ESPNU","Sports",["ESPN U","ESPNU"],["ESPNU HD","ESPNU"]),
 (204,"ESPN News","Sports",["ESPN News", "ESPNews", "ESPN News FHD"],["ESPNEWS HD","ESPNEWS"]),
 (205,"SEC Network","Sports",["ESPN SEC Network","SEC Network"],["SEC Network HD","SEC Network"]),
 (206,"ACC Network","Sports",["ACC Network"],["ACC Network HD","ACC Network"]),
 (207,"FS1","Sports",["FOX Sports 1"],["FS1 HD","FOX Sports 1 HD","Fox Sports 1"]),
 (208,"FS2","Sports",["FOX Sports 2"],["FS2 HD","FOX Sports 2 HD","Fox Sports 2"]),
 (209,"NFL Network","Sports",["NFL Network"],["NFL Network HD","NFL Network"]),
 (210,"NFL RedZone","Sports",["NFL RedZone"],["NFL RedZone HD","NFL RedZone"]),
 (211,"NBA TV","Sports",["NBA TV"],["NBA TV HD","NBA TV"]),
 (212,"MLB Network","Sports",["MLB Network"],["MLB Network HD","MLB Network"]),
 (213,"NHL Network","Sports",["NHL Network"],["NHL Network HD","NHL Network"]),
 (214,"CBS Sports Network","Sports",["CBS Sports Network","CBS Sports Network (cbssn)"],["CBS Sports Network HD","CBS Sports Network"]),
 (215,"Big Ten Network","Sports",["Big Ten Network","Big Ten Network (btn )"],["Big Ten Network HD","Big Ten Network"]),
 (216,"Golf Channel","Sports",["Golf Channel"],["Golf Channel HD","Golf Channel"]),
 (217,"Tennis Channel","Sports",["Tennis Channel"],["Tennis Channel HD","Tennis Channel"]),
 (218,"beIN Sports","Sports",["beIN Sports","beIN Sports USA"],["beIN Sports USA HD","beIN SPORTS HD","beIN SPORTS"]),
 (219,"FanDuel Sports","Sports",["FanDuel TV","FanDuel"],["FanDuel TV","FanDuel"]),
 (220,"WWE Network","Sports",["WWE Network"],["WWE Network"]),
 # ---- Networks 300s (Detroit locals use their real numbers)
 (302,"FOX 2 Detroit","Entertainment",["WJBK Detroit MI (FOX)"],["WJBK-DT","WJBK"]),
 (304,"NBC 4 Detroit","Entertainment",["WDIV Detroit MI (NBC)"],["WDIV-DT","WDIV"]),
 (307,"ABC 7 Detroit","Entertainment",["WXYZ Detroit MI (ABC)"],["WXYZ-DT","WXYZ"]),
 (362,"CBS 62 Detroit","Entertainment",["WWJ Detroit MI (CBS)"],["WWJ-DT","WWJ"]),
 (310,"CBS","Entertainment",["CBS","Cbsny"],["WCBS-DT","CBS East"]),
 (311,"NBC","Entertainment",["NBC","Nbcny"],["WNBC-DT","NBC East"]),
 (312,"ABC","Entertainment",["ABC","ABC Ny"],["WABC-DT","ABC East"]),
 (313,"FOX","Entertainment",["FOX","Foxny"],["WNYW-DT","FOX East"]),
 (314,"The CW","Entertainment",["Cw","Cw Pix 11", "CW"],["WPIX-DT","The CW"]),
 (315,"PBS","Entertainment",["PBS"],["PBS Stream","PBS HD","PBS"]),
 (316,"ION","Entertainment",["ION"],["ION Television HD","ION Television"]),
 (317,"MyNetworkTV","Entertainment",["MyNetworkTV"],["My Network","MyNetworkTV"]),
 # ---- Entertainment 320-399
 (320,"TNT","Entertainment",["TNT"],["TNT HD","TNT"]),
 (321,"TBS","Entertainment",["Tbs","TBS"],["TBS HD","TBS"]),
 (322,"FX","Entertainment",["FX"],["FX HD","FX"]),
 (323,"FXX","Entertainment",["FXX"],["FXX HD","FXX"]),
 (324,"AMC","Entertainment",["Amc"],["AMC HD","AMC"]),
 (325,"Paramount Network","Entertainment",["Paramount Network"],["Paramount Network HD","Paramount Network"]),
 (326,"Comedy Central","Entertainment",["Comedy Central"],["Comedy Central HD","Comedy Central"]),
 (327,"Syfy","Entertainment",["Syfy"],["Syfy HD","SYFY"]),
 (328,"Freeform","Entertainment",["Freeform"],["Freeform HD","Freeform"]),
 (329,"E!","Entertainment",["E! Entertainment Television", "E! Entertainment Television"],["E! Entertainment Television HD","E! Entertainment HD","E! Entertainment Television"]),
 (330,"BET","Entertainment",["Bet","BET"],["BET HD","BET"]),
 (331,"VH1","Entertainment",["Vh 1","VH1"],["VH1 HD","VH1"]),
 (332,"MTV","Entertainment",["MTV"],["MTV - Music Television HD","MTV HD","MTV"]),
 (333,"Lifetime","Entertainment",["Lifetime"],["Lifetime HD","Lifetime"]),
 (334,"Hallmark Channel","Entertainment",["Hallmark Channel","The Hallmark Channel"],["Hallmark Channel HD","Hallmark Channel"]),
 (335,"Hallmark Mystery","Entertainment",["Hallmark Mystery","Hallmark Movies & Mysterie"],["Hallmark Mystery HD","Hallmark Mystery"]),
 (336,"Hallmark Family","Entertainment",["Hallmark Family"],["Hallmark Family"]),
 (337,"truTV","Entertainment",["Tru TV","truTV"],["truTV HD","truTV"]),
 (338,"Court TV","Entertainment",["Court TV"],["Court TV"]),
 (339,"CMT","Entertainment",["Cmt","CMT"],["CMT HD","CMT"]),
 (340,"TV One","Entertainment",["TV One"],["TV ONE HD","TV One HD","TV One"]),
 (341,"OWN","Entertainment",["OWN"],["Oprah Winfrey Network HD","OWN HD","OWN"]),
 (342,"Oxygen","Entertainment",["Oxygen"],["Oxygen True Crime HD","Oxygen"]),
 (343,"Pop","Entertainment",["Pop"],["POP HD","Pop"]),
 (344,"Logo","Entertainment",["Logo","Logo TV"],["Logo HD","LOGO"]),
 (345,"MeTV","Entertainment",["Metv","MeTV"],["Me TV Network","MeTV"]),
 (346,"Antenna TV","Entertainment",["Antenna TV"],["Antenna TV"]),
 (347,"Cozi TV","Entertainment",["Cozi TV"],["COZI TV","Cozi TV"]),
 (348,"Comet","Entertainment",["Comet"],["Comet"]),
 (349,"Buzzr","Entertainment",["Buzzr"],["BUZZR Stream","Buzzr"]),
 (350,"Grit","Entertainment",["Grit"],["Grit"]),
 (351,"Heroes & Icons","Entertainment",["Heroes & Icons"],["Heroes and Icons Network SD","Heroes & Icons"]),
 (352,"Bounce","Entertainment",["Bounce TV"],["Bounce TV","Bounce"]),
 (353,"Charge!","Entertainment",["Charge!"],["CHARGE!","Charge!"]),
 (354,"Story Television","Entertainment",["Story Television"],["Story","Story Television"]),
 (355,"Ion Mystery","Entertainment",["Ion Mystery"],["ION Mystery"]),
 (356,"AXS TV","Entertainment",["Axs TV"],["AXS TV HD","AXS TV"]),
 # ---- Reality / lifestyle 400s
 (401,"Bravo","Reality",["Bravo"],["Bravo HD","Bravo"]),
 (402,"TLC","Reality",["Tlc","TLC"],["TLC HD (US)","TLC HD","TLC"]),
 (403,"A&E","Reality",["A&e","A&E"],["A&E HD","A&E"]),
 (404,"History","Reality",["History"],["History HD","HISTORY HD","History"]),
 (405,"Discovery","Reality",["Discovery Channel"],["Discovery Channel HD","Discovery Channel"]),
 (406,"Investigation Discovery","Reality",["Investigation Discovery (id )","Investigation Discovery"],["Investigation Discovery HD","Investigation Discovery"]),
 (407,"Animal Planet","Reality",["Animal Planet"],["Animal Planet HD","Animal Planet"]),
 (408,"Nat Geo","Reality",["National Geographic (ngc)"],["National Geographic HD","National Geographic"]),
 (409,"Nat Geo Wild","Reality",["Nat Geo Wild","National Geographic Wild"],["National Geographic Wild HD","Nat Geo WILD HD","Nat Geo WILD"]),
 (410,"Travel Channel","Reality",["Travel Channel"],["The Travel Channel HD","Travel Channel HD","Travel Channel"]),
 (411,"WE tv","Reality",["Wetv","WE tv"],["WE tv HD","WE tv"]),
 (412,"Crime + Investigation","Reality",["Crime+ Investigation"],["Crime and Investigation Network HD","Crime & Investigation","Crime + Investigation"]),
 (413,"Science Channel","Reality",["Science Channel"],["Science Channel HD","Science"]),
 (414,"Smithsonian Channel","Reality",["Smithsonian Channel"],["Smithsonian HD Network","Smithsonian Channel HD","Smithsonian Channel"]),
 (415,"Destination America","Reality",["Destination America"],["Destination America HD","Destination America"]),
 (416,"Discovery Life","Reality",["Discovery Life Channel"],["Discovery Life Channel","Discovery Life"]),
 # ---- Food & home 500s
 (501,"Food Network","Food",["The Food Network"],["Food Network HD","Food Network"]),
 (502,"HGTV","Food",["Hgtv","HGTV"],["Home and Garden Television HD","HGTV HD","HGTV"]),
 (503,"Cooking Channel","Food",["Cooking Channel"],["Cooking Channel HD","Cooking Channel"]),
 # ---- Kids 600s
 (601,"Disney Channel","Kids",["Disney Channel"],["Disney Channel HD","Disney Channel"]),
 (602,"Disney Junior","Kids",["Disney Jr"],["Disney Junior HD","Disney Junior"]),
 (603,"Disney XD","Kids",["Disney Xd"],["Disney XD HD","Disney XD"]),
 (604,"Nickelodeon","Kids",["Nickelodeon"],["Nickelodeon HD","Nickelodeon"]),
 (605,"Nick Jr.","Kids",["Nick Jr"],["Nick Jr HD","Nick Jr. HD","Nick Jr."]),
 (606,"Cartoon Network","Kids",["Cartoon Network"],["Cartoon Network HD","Cartoon Network"]),
 (607,"Boomerang","Kids",["Boomerang"],["Boomerang"]),
 (608,"Universal Kids","Kids",["Universal Kids"],["Universal Kids"]),
 (609,"Discovery Family","Kids",["Discovery Family"],["Discovery Family Channel HD","Discovery Family Channel","Discovery Family"]),
 (610,"PBS Kids","Kids",["PBS Kids"],["PBS KIDS HD","PBS Kids"]),
 # ---- Movies 700s
 (701,"HBO","Movies",["Hbo"],["HBO East","HBO HD","HBO"]),
 (702,"HBO 2","Movies",["Hbo 2"],["HBO2 HD","HBO 2 East","HBO 2"]),
 (703,"HBO Signature","Movies",["Hbo Signature"],["HBO Signature HD","HBO Signature","HBO Signature East"]),
 (704,"HBO Comedy","Movies",["Hbo Comedy"],["HBO Comedy HD","HBO Comedy","HBO Comedy East"]),
 (705,"HBO Family","Movies",["Hbo Family"],["HBO Family","HBO Family East"]),
 (706,"HBO Zone","Movies",["Hbo Zone"],["HBO Zone HD","HBO Zone","HBO Zone East"]),
 (707,"Showtime","Movies",["Showtime"],["Paramount+ with Showtime HD","Showtime East","SHOWTIME HD","Showtime"]),
 (708,"Showtime 2","Movies",["Showtime 2 (sho 2)","Showtime 2"],["Showtime 2 HD","Showtime 2","SHO2"]),
 (709,"Cinemax","Movies",["Cinemax Hits"],["Cinemax HD","Cinemax","MAX HD"]),
 (710,"Starz","Movies",["Starz"],["Starz HD","STARZ East","Starz"]),
 (711,"Starz Encore","Movies",["Starz Encore"],["Starz Encore HD","Starz Encore","STARZ ENCORE East"]),
 (712,"MGM+","Movies",["MGM+","Mgm+ Epix"],["MGM+","MGM+ HD"]),
 (713,"TCM","Movies",["Tcm","TCM"],["Turner Classic Movies HD","Turner Classic Movies"]),
 (714,"IFC","Movies",["IFC"],["IFC HD","IFC"]),
 (715,"The Movie Channel","Movies",["The Movie Channel"],["The Movie Channel HD","The Movie Channel","TMC"]),
 (716,"Movies!","Movies",["Movies!"],["Movies!"]),
 (717,"Lifetime Movies","Movies",["Lifetime Movies"],["LMN HD","Lifetime Movie Network HD","LMN"]),
 # ---- Spanish 800s
 (801,"Univision","Spanish",["Univision"],["Univision Network HD","Univision HD","Univision"]),
 (802,"Telemundo","Spanish",["Telemundo"],["Telemundo Satellite Feed","Telemundo HD","Telemundo"]),
 (803,"UniMás","Spanish",["UniMás","Unimas"],["UniMás","UniMas"]),
 (804,"TUDN","Spanish",["TUDN"],["TUDN","TUDN HD"]),
 (805,"ESPN Deportes","Spanish",["ESPN Deportes"],["ESPN Deportes HD","ESPN Deportes"]),
 (806,"FOX Deportes","Spanish",["FOX Deportes"],["Fox Deportes HD","FOX Deportes HD","Fox Deportes"]),
 (807,"NBC Universo","Spanish",["NBC Universo"],["UNIVERSO HD","NBC Universo HD","NBC Universo"]),
]


# Extra iptv-org channel ids per channel name (affiliates / feeds that carry the network) — iptv-org/iptv API.
IPTV_EXTRA = {
    "FOX": ["Fox.us"], "CBS": ["CBS.us"], "NBC": ["NBC.us"], "ABC": ["ABC.us"],
    "Telemundo": ["TelemundoCorpusChristi.us", "TelemundoInternacional.us"],
    "CBS News 24/7": ["CBSNews247.us"], "The CW": ["TheCW.us"], "E!": ["E.us"],
    "Investigation Discovery": ["InvestigationDiscovery.us"], "Food Network": ["FoodNetwork.us"],
    "Disney Junior": ["DisneyJunior.us"], "Univision": ["Univision.us"],
    # AccuWeather's own free 24/7 stream (AccuWeather NOW on Plex/Roku/Vizio/Xumo): same live weather desk as the network
    "AccuWeather": ["AccuWeatherNOW.us"],
}
# Pluto TV (free, legal) channels by their Pluto name; the TV opens its own Pluto session.
PLUTO = {
    "CBS News 24/7": "CBS News 24/7", "NBC News NOW": "NBC News NOW", "ABC News Live": "ABC News Live",
    "LiveNOW from FOX": "LiveNOW from FOX", "FOX Weather": "FOX Weather", "CBS 62 Detroit": "CBS News Detroit",
    "FOX 2 Detroit": "FOX LOCAL Detroit",
}
# Pluto ids for channels Pluto only lists to viewers in their region (the hourly job runs outside Michigan, so its
# Pluto list has no "FOX LOCAL Detroit"; the TV in Detroit does). Used when the name isn't in this run's list.
PLUTO_IDS = {"FOX 2 Detroit": "667f3779ca746800086fdc44", "CBS 62 Detroit": "634f2610d5023700078f7dee"}
# The stations' own free 24/7 streams (plain HLS from their websites, no login): {channel name: [(url, label), ...]}.
# They carry the station's local news and simulcasts; during network shows some show a "please wait" card.
OFFICIAL = {
    "NBC 4 Detroit": [("https://pubads.g.doubleclick.net/ssai/event/-2ZiaXcPRBaDmq0dLLnpOQ/master.m3u8", "Local 4+ (clickondetroit.com)")],
    "ABC 7 Detroit": [("https://content.uplynk.com/channel/9c9e4e410b5a471391c116166d8c010e.m3u8", "7 News Detroit (wxyz.com)")],
}

# DaddyLive (thedaddy.li) US feeds: {channel name: [(DaddyLive channel number, cast-player embed page), ...]}.
# Each was played on 2026-12-01 ~9:30-10 PM ET and checked by picture + ear (faster-whisper): US English feed (NBC
# Universo: the US Spanish channel). The embed page is only a shortcut for the TV; the health job refreshes it.
# Left out: CBS Sports Network (308: grey, broken picture), MeTV (662: grey, no sound), WWE Network (376: offline, 404).
DLHD = {
 "CNBC": [(309, "https://waterera.net/e/nesxpwl110ul1")],
 "NewsNation": [(292, "https://waterera.net/e/mbfro5vjxd3kk")],
 "Antenna TV": [(283, "https://waterera.net/e/1n5yp6kb4mkmh")],
 "Cozi TV": [(748, "https://waterera.net/e/nesxhcf11rap4")],
 "Comedy Central": [(310, "https://waterera.net/e/d2695mac448xt")],
 "Discovery Life": [(311, "https://waterera.net/e/o9m2i64hivhsf")],
 "E!": [(315, "https://waterera.net/e/vg4qubq2zhk56")],
 "FXX": [(298, "https://waterera.net/e/3hqc7p70dn94")],
 "Freeform": [(301, "https://waterera.net/e/86xma57g4vd1q")],
 "Grit": [(752, "https://waterera.net/e/k5aipdvf1d31z")],
 "Hallmark Mystery": [(296, "https://waterera.net/e/9pbvw1soe996y")],
 "Heroes & Icons": [(282, "https://waterera.net/e/mbfrogcj0kh5r")],
 "HBO Comedy": [(690, "https://waterera.net/e/6rzbuka8175bt")],
 "Logo": [(849, "https://waterera.net/e/3hqcrf40waju1")],
 "Lifetime Movies": [(389, "https://waterera.net/e/xzwfgibysnbey")],
 "MGM+": [(791, "https://waterera.net/e/4yinl20rkc01u")],
 "Nat Geo": [(328, "https://waterera.net/e/6rzbcb98iq1u6")],
 "Nat Geo Wild": [(745, "https://waterera.net/e/hojdyn73c771q")],
 "NBC Universo": [(845, "https://waterera.net/e/d269ntfch9is")],
 "Oxygen": [(332, "https://waterera.net/e/ithsr5n7rogpj")],
 "Science Channel": [(294, "https://waterera.net/e/fkl7ma1e1ylk1")],
 "Showtime 2": [(792, "https://waterera.net/e/86xm5a6gum19o")],
 "Starz Encore": [(975, "https://waterera.net/e/twouv1uij3bqy")],
 "ESPN": [(44, "https://waterera.net/e/b1kyb8bmdgqb1")],
 "ESPN2": [(45, "https://waterera.net/e/vg4jvha2yz7rw")],
 "ESPNU": [(316, "https://waterera.net/e/86xman0guksmz")],
 "ESPN News": [(288, "https://waterera.net/e/2vrpu00d3dciz")],
 "FS1": [(39, "https://waterera.net/e/yxtfy1745anb9")],
 "FS2": [(758, "https://waterera.net/e/twou8o4ihhpxu")],
 "NBA TV": [(404, "https://waterera.net/e/5sctmf9kbslni")],
 "NFL Network": [(405, "https://waterera.net/e/acgheutl8kp7b")],
 "NFL RedZone": [(667, "https://waterera.net/e/jme6thbq9altv")],
 "NHL Network": [(663, "https://waterera.net/e/03par7hwsk8v9")],
 "MLB Network": [(399, "https://waterera.net/e/vg4qug82yslxf")],
 "Big Ten Network": [(397, "https://waterera.net/e/qjn80jvpa6576")],
 "SEC Network": [(385, "https://waterera.net/e/hojd7qd3cy2cf")],
 "ACC Network": [(664, "https://waterera.net/e/k5aipbjfjnpfb")],
 "Golf Channel": [(318, "https://waterera.net/e/cd8okpfary33y")],
 "Tennis Channel": [(40, "https://waterera.net/e/yxtfyb64xhvbm")],
 "TNT": [(338, "https://waterera.net/e/k5aimxqfjo5t4")],
 "TBS": [(336, "https://waterera.net/e/b1k4o6dmy6b1u")],
 "truTV": [(341, "https://waterera.net/e/r471djz6mcsb9")],
 "beIN Sports": [(425, "https://waterera.net/e/ul201b6sd6s6q")],
}

# The "top 60" watched for alerts (health job opens a GitHub issue if fewer than 70 % of these work).
TOP = [101,102,103,104,105,106,107,117,118,112, 201,202,203,205,207,209,211,214,215,216,
       302,304,307,362,310,311,312,313,314,320,321,322,324,326,327,329,330,333,334,401,
       402,403,404,405,406,407,408,410,501,502,601,602,604,606,701,707,710,713,801,802]

# Sources seen playing the wrong channel at times (the identity check can only catch it while it happens):
# always offered last for that channel.  {channel name: [source key, ...]}
# Sources heard speaking another language (checked by ear, 2026-11-30): dropped outright, not just offered last,
# so "Switch link" never lands on them. The hourly language check (linklang.py) finds new ones automatically.
FOREIGN = {"CNBC", "Nat Geo"}   # for these channels, the DEMOTE entries below are foreign feeds -> removed

DEMOTE = {# 2026-12-26, looked at one by one: Telemundo Internacional (other programmes, no Premier League), a Corpus Christi
          # station that shows a city camera, NBC 10 Philadelphia, and Pluto's "watch elsewhere" card
          "Telemundo": ["iptv:http://190.60.46.156:8089/TELEMUNDO/index.m3u8",
                        "iptv:http://138.121.15.230:9002/TELEMUNDO/index.m3u8",
                        "iptv:http://168.196.127.137:6001/play/a05t/index.m3u8",
                        "iptv:http://190.93.224.42/TELEMUNDO/index.m3u8",
                        "iptv:https://content.uplynk.com/channel/b6a96ed39d694ae1b738faa98cf7dd3f.m3u8",
                        "iptv:https://jmp2.uk/plu-5cf96cc422df39f1a338d165.m3u8",
                        "iptv:https://service-stitcher.clusters.pluto.tv/v1/stitch/embed/hls/channel/5cf96cc422df39f1a338d165/master.m3u8?deviceId=channel&deviceModel=web&deviceVersion=1.0&appVersion=1.0&deviceType=rokuChannel&deviceMake=rokuChannel&deviceDNT=1&advertisingId=channel&embedPartner=rokuChannel&appName=rokuchannel&is_lat=1&bmodel=bm1&content=channel&platform=web&tags=ROKU_CONTENT_TAGS&coppa=false&content_type=livefeed&rdid=channel&genre=ROKU_ADS_CONTENT_GENRE&content_rating=ROKU_ADS_CONTENT_RATING&studio_id=viacom&channel_id=channel",
                        "iptv:https://d368vp0qqzvkid.cloudfront.net/11603/88889705/hls/master.m3u8?ads.xumo_channelId=88889705a&ads.xumo_ifaType=&ads.xumo_providerId=3819&ads.xumo_providerName=NBCNPHI"],
          "FOX News": ["ns:nuvio_sport_cdn_ch_xx_fox-news"],   # 2026-11-29: showed CNN on the emulator
          # 2026-11-30: only cdnlive "CNBC US" is the US feed (US drug ads, Shark Tank at night). The others are
          # CNBC Arabia (Arabic), CNBC Bazaar (Hindi), CNBC International/Europe (Squawk Box at 7 PM ET)
          "CNBC": ["ns:nuvio_sport_cdn_ch_xx_cnbc", "iptv:https://cnbc-live.akamaized.net/cnbc/master.m3u8",
                   "iptv:https://n18syndication.akamaized.net/bpk-tv/CNBC_Bazaar_NW18_MOB/output01/master.m3u8",
                   "iptv:https://jmp2.uk/stvp-GBBD3600001NO",
                   "iptv:https://tvsen6.aynaott.com/cnbc/index.m3u8?e=1784102539&u=ee5437a7-c16b-4700-b317-a41b77d5cba9&token=79af8268c0330df2560ca626432a0d66",
                   "iptv:https://amg01079-nbcuuk-amg01079c1-lg-de-2031.playouts.now.amagi.tv/playlist/amg01079-nbcuukfast-cnbcpe-lgde/playlist.m3u8"],
          # 2026-11-30: only the iptv-org link is US Nat Geo in English (Gordon Ramsay: Uncharted on schedule);
          # the rest are Polish/Spanish/Bulgarian/Czech dubs of European Nat Geo
          "Nat Geo": ["ns:nuvio_sport_dlv_ch_328_national-geographic-ngc", "iptv:http://92.114.85.87:8006/play/a00a/index.m3u8",
                      "iptv:http://138.121.15.230:9002/NAT-GEO/index.m3u8", "iptv:http://213.91.179.28:8000/play/a0ct",
                      "iptv:http://88.212.15.50/live/test_ngc/playlist.m3u8", "iptv:http://158.172.217.18:8000/play/a0nh/index.m3u8",
                      # English, but far too slow: a 6-s piece takes 6.6 s on the TV, 10.5 s on the Mac (2026-11-30)
                      "iptv:http://212.5.144.156:8080/natgeo/index.m3u8"],
          # 2026-12-01: an Uzbek IPTV host (Russian-dubbed feeds); the US one is 23.237.104.106 USA_NAT_GEO_WILD
          "Nat Geo Wild": ["iptv:https://stream8.cinerama.uz/1042/tracks-v1a1/mono.m3u8", "iptv:https://stream8.cinerama.uz/1042/index.m3u8"]}
