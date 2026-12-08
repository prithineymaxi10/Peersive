"""Hand-curated websites and apps that extend data/categories.csv (run scripts/extend_categories.py to merge them)."""

CATALOG: dict[str, str] = {
    "Entertainment": """
        youtube.com youtu.be netflix.com primevideo.com hotstar.com disneyplus.com hulu.com max.com hbomax.com peacocktv.com paramountplus.com
        appletv.apple.com tv.apple.com crunchyroll.com funimation.com hidive.com vimeo.com dailymotion.com bilibili.com iq.com viki.com mubi.com
        jiocinema.com sonyliv.com zee5.com voot.com mxplayer.in altbalaji.com erosnow.com hoichoi.tv aha.video sunnxt.com lionsgateplay.com
        tubitv.com pluto.tv roku.com plex.tv fubo.tv sling.com philo.com crackle.com vudu.com imdb.com rottentomatoes.com letterboxd.com
        themoviedb.org trakt.tv justwatch.com tvtime.com myanimelist.net anilist.co kitsu.io animixplay.to gogoanime.cl 9anime.to
        webtoons.com tapas.io mangadex.org mangaplus.shueisha.co.jp pocketfm.com audible.com kukufm.com 9gag.com imgur.com ifunny.co
        knowyourmeme.com buzzfeed.com boredpanda.com cracked.com collegehumor.com theonion.com ign.com gamespot.com kotaku.com polygon.com
        eurogamer.net pcgamer.com rockpapershotgun.com vulture.com variety.com deadline.com hollywoodreporter.com tmz.com people.com
        eonline.com pinkvilla.com bollywoodhungama.com filmfare.com koimoi.com tiktok.com kick.com rumble.com odysee.com
        vlc vlc_media_player mpv mpc-hc64 potplayer plexmediaserver kodi netflix_app disneyplus_app primevideo_app hbo_max movies_&_tv
        """,
    "Social Media": """
        facebook.com fb.com fb.watch instagram.com x.com twitter.com threads.net bsky.app bluesky.social mastodon.social tumblr.com pinterest.com
        reddit.com redd.it old.reddit.com snapchat.com tiktok.com vk.com ok.ru weibo.com weixin.qq.com douyin.com xiaohongshu.com kuaishou.com
        linkedin.com quora.com medium.com lemmy.world kbin.social truthsocial.com gab.com parler.com minds.com mewe.com clubhouse.com
        sharechat.com moj.app josh.app chingari.io koo.app roposo.com trell.co lokal.app hike.in tinder.com bumble.com hinge.co okcupid.com
        happn.com badoo.com grindr.com aisle.co trulymadly.com coffeemeetsbagel.com match.com eharmony.com shaadi.com jeevansathi.com
        bharatmatrimony.com discord.com discordapp.com telegram.org web.telegram.org web.whatsapp.com whatsapp.com signal.org messenger.com
        slack.com be.real beli.al flickr.com 500px.com deviantart.com goodreads.com untappd.com nextdoor.com yubo.live omegle.com
        ome.tv chatroulette.com holla.com monkey.app wizz.app yik-yak.com sidechat.app
        facebook instagram twitter reddit tiktok snapchat pinterest tumblr linkedin discord telegram whatsapp signal threads bluesky
        """,
    "Communication": """
        gmail.com mail.google.com outlook.com outlook.live.com outlook.office.com mail.yahoo.com mail.proton.me proton.me protonmail.com
        zoho.com/mail mail.zoho.com fastmail.com tutanota.com tuta.com hey.com icloud.com mail.aol.com gmx.com yandex.com/mail
        zoom.us meet.google.com teams.microsoft.com webex.com gotomeeting.com whereby.com jitsi.org meet.jit.si bluejeans.com skype.com
        slack.com app.slack.com mattermost.com rocket.chat element.io matrix.org chat.google.com hangouts.google.com chanty.com flock.com
        twist.com zulip.com chat.openai.com loom.com around.co gather.town cal.com calendly.com doodle.com
        outlook thunderbird mailspring em_client eudora postbox mailbird zoom teams ms-teams slack webex skype skype_for_business
        whatsapp telegram signal viber line wechat discord element mattermost jitsi_meet zulip
        """,
    "Technology & Development": """
        github.com gitlab.com bitbucket.org sourcehut.org codeberg.org stackoverflow.com stackexchange.com serverfault.com superuser.com
        askubuntu.com npmjs.com yarnpkg.com pypi.org crates.io pkg.go.dev rubygems.org packagist.org nuget.org maven.org mvnrepository.com
        developer.mozilla.org developer.apple.com developer.android.com learn.microsoft.com docs.python.org docs.oracle.com
        docs.docker.com hub.docker.com kubernetes.io helm.sh terraform.io registry.terraform.io ansible.com jenkins.io circleci.com
        travis-ci.com drone.io buildkite.com codecov.io sonarcloud.io snyk.io sentry.io datadoghq.com grafana.com prometheus.io newrelic.com
        splunk.com elastic.co kibana.dev logz.io papertrail.com pagerduty.com statuspage.io vercel.com netlify.com render.com railway.app
        fly.io heroku.com digitalocean.com linode.com vultr.com hetzner.com cloudflare.com fastly.com aws.amazon.com console.aws.amazon.com
        portal.azure.com console.cloud.google.com firebase.google.com supabase.com planetscale.com mongodb.com redis.io postgresql.org
        mysql.com sqlite.org cockroachlabs.com neon.tech upstash.com algolia.com stripe.com dashboard.stripe.com twilio.com sendgrid.com
        mailgun.com postman.com insomnia.rest swagger.io openapis.org graphql.org apollographql.com hasura.io prisma.io typeorm.io
        reactjs.org react.dev vuejs.org angular.io svelte.dev nextjs.org nuxt.com remix.run astro.build vitejs.dev webpack.js.org
        tailwindcss.com getbootstrap.com mui.com chakra-ui.com ant.design tensorflow.org pytorch.org scikit-learn.org keras.io
        huggingface.co kaggle.com colab.research.google.com paperswithcode.com wandb.ai mlflow.org openai.com platform.openai.com
        anthropic.com console.anthropic.com docs.anthropic.com replicate.com together.ai cohere.com mistral.ai ollama.com lmstudio.ai
        leetcode.com hackerrank.com codeforces.com codechef.com atcoder.jp geeksforgeeks.org w3schools.com tutorialspoint.com
        javatpoint.com freecodecamp.org codecademy.com exercism.org codewars.com projecteuler.net adventofcode.com roadmap.sh
        dev.to hashnode.com hackernoon.com css-tricks.com smashingmagazine.com stackshare.io alternativeto.net regex101.com
        jsfiddle.net codepen.io codesandbox.io stackblitz.com replit.com glitch.com jsbin.com playcode.io godbolt.org
        carbon.now.sh ray.so excalidraw.com draw.io app.diagrams.net mermaid.live whimsical.com lucidchart.com
        code code_insiders devenv pycharm pycharm64 idea64 webstorm64 phpstorm64 goland64 clion64 rider64 rubymine64 datagrip64
        androidstudio64 studio64 sublime_text notepad++ atom cursor windsurf zed vim nvim gvim emacs eclipse netbeans64 xcode
        windowsterminal cmd powershell pwsh wt wsl bash git-bash gitkraken sourcetree githubdesktop tortoisegit docker_desktop
        postman insomnia dbeaver datagrip tableplus ssms sqldeveloper mysqlworkbench pgadmin4 robo3t compass mongodbcompass
        putty winscp filezilla mobaxterm termius xshell iterm2 terminal alacritty wezterm hyper kitty warp
        node python python3 java javaw dotnet cargo go ruby php
        """,
    "Productivity": """
        docs.google.com sheets.google.com slides.google.com forms.google.com drive.google.com calendar.google.com keep.google.com
        tasks.google.com sites.google.com notebooklm.google.com notion.so notion.site coda.io airtable.com clickup.com asana.com
        trello.com monday.com basecamp.com wrike.com smartsheet.com teamwork.com todoist.com ticktick.com any.do things3.com
        microsoft.com/todo to-do.office.com evernote.com onenote.com obsidian.md logseq.com roamresearch.com remnote.com craft.do
        bear.app standardnotes.com simplenote.com joplinapp.org workflowy.com dynalist.io mem.ai reflect.app capacities.io
        office.com office365.com onedrive.live.com sharepoint.com dropbox.com box.com mega.nz pcloud.com sync.com icloud.com/pages
        linear.app jira.com atlassian.net confluence.com shortcut.com height.app plane.so youtrack.jetbrains.com productboard.com
        miro.com mural.co figjam.com lucid.app jamboard.google.com freeform.apple.com
        zapier.com ifttt.com make.com n8n.io pipedream.com integromat.com bardeen.ai
        grammarly.com languagetool.org hemingwayapp.com quillbot.com deepl.com translate.google.com wordtune.com
        chatgpt.com claude.ai gemini.google.com copilot.microsoft.com perplexity.ai poe.com you.com bard.google.com pi.ai
        jasper.ai copy.ai writesonic.com notion.ai otter.ai fireflies.ai fathom.video krisp.ai descript.com
        docusign.com pandadoc.com adobe.com/acrobat smallpdf.com ilovepdf.com pdf24.org sejda.com pdfescape.com
        typeform.com surveymonkey.com tally.so jotform.com formstack.com
        forest.app rescuetime.com toggl.com clockify.me harvestapp.com timecamp.com
        winword excel powerpnt onenote outlook_calendar msaccess mspub visio project acrobat acrord32 soffice libreoffice swriter scalc
        simpress notepad calculator calc sticky_notes stickynotes onenote_app obsidian notion evernote typora marktext zettlr ia_writer
        scrivener ulysses sumatrapdf foxitreader pdfxchange
        """,
    "Design & Creativity": """
        figma.com canva.com framer.com webflow.com wix.com squarespace.com wordpress.com wordpress.org godaddy.com weebly.com
        dribbble.com behance.net awwwards.com siteinspire.com pinterest.com/design coolors.co colorhunt.co fontsquirrel.com fonts.google.com
        dafont.com myfonts.com adobe.com/creativecloud creativecloud.adobe.com fonts.adobe.com spline.design rive.app lottiefiles.com
        sketchapp.com invisionapp.com zeplin.io abstract.com marvelapp.com uizard.io penpot.app lunacy.docs.icons8.com
        icons8.com flaticon.com iconfinder.com thenounproject.com fontawesome.com heroicons.com phosphoricons.com undraw.co
        unsplash.com pexels.com pixabay.com freepik.com shutterstock.com gettyimages.com istockphoto.com depositphotos.com stock.adobe.com
        midjourney.com leonardo.ai ideogram.ai playground.com firefly.adobe.com dream.ai
        figma illustrator indesign xd sketch inkscape krita affinitydesigner affinitypublisher coreldraw gravit canva blender
        cinema4d maya 3dsmax zbrush substancepainter houdini unity unrealeditor godot sketchup fusion360 autocad solidworks freecad
        procreate clipstudiopaint paint.net mspaint gimp mypaint sai
        """,
    "Photo & Video Editing": """
        photoshop lightroom lightroomclassic bridge premiere_pro premierepro afterfx after_effects audition mediaencoder
        davinciresolve resolve capcut filmora vegas vegaspro camtasia shotcut openshot kdenlive hitfilm movavi wondershare
        obs obs64 streamlabs xsplit handbrake ffmpeg avidemux lossless_cut inshot vn_editor
        gimp darktable rawtherapee capture_one phototheque faststone irfanview xnview picasa
        remove.bg photopea.com pixlr.com fotor.com befunky.com canva.com/photo-editor picsart.com lightricks.com vsco.co
        clipchamp.com kapwing.com veed.io flixier.com invideo.io animoto.com biteable.com
        """,
    "Education": """
        wikipedia.org wikimedia.org wiktionary.org wikibooks.org khanacademy.org coursera.org udemy.com edx.org udacity.com skillshare.com
        masterclass.com domestika.org pluralsight.com linkedin.com/learning oreilly.com datacamp.com codecademy.com brilliant.org
        duolingo.com babbel.com busuu.com memrise.com rosettastone.com lingoda.com italki.com preply.com cambly.com hellotalk.com
        quizlet.com anki.net ankiweb.net brainly.com chegg.com coursehero.com studocu.com scribd.com slideshare.net
        byjus.com unacademy.com vedantu.com physicswallah.live pw.live toppr.com doubtnut.com meritnation.com embibe.com testbook.com
        gradeup.co careers360.com shiksha.com collegedunia.com nptel.ac.in swayam.gov.in ndl.iitkgp.ac.in diksha.gov.in
        scholar.google.com researchgate.net academia.edu jstor.org sciencedirect.com springer.com nature.com science.org arxiv.org
        pubmed.ncbi.nlm.nih.gov semanticscholar.org ssrn.com openreview.net biorxiv.org medrxiv.org ieee.org acm.org zotero.org
        mendeley.com overleaf.com
        classroom.google.com canvas.instructure.com blackboard.com moodle.org schoology.com edmodo.com seesaw.me kahoot.com
        nearpod.com padlet.com mentimeter.com ted.com ed.ted.com crashcourse.com
        britannica.com merriam-webster.com dictionary.com thesaurus.com oxfordlearnersdictionaries.com
        wolframalpha.com desmos.com geogebra.org symbolab.com mathway.com photomath.com
        """,
    "News & Media": """
        news.google.com news.yahoo.com msn.com bing.com/news apple.news flipboard.com feedly.com inoreader.com newsbreak.com smartnews.com
        nytimes.com washingtonpost.com wsj.com ft.com economist.com bloomberg.com reuters.com apnews.com npr.org pbs.org
        bbc.com bbc.co.uk cnn.com foxnews.com msnbc.com nbcnews.com cbsnews.com abcnews.go.com usatoday.com latimes.com
        theguardian.com independent.co.uk telegraph.co.uk dailymail.co.uk mirror.co.uk thesun.co.uk skynews.com
        aljazeera.com dw.com france24.com rt.com scmp.com japantimes.co.jp straitstimes.com channelnewsasia.com
        timesofindia.indiatimes.com indiatimes.com thehindu.com indianexpress.com hindustantimes.com ndtv.com news18.com
        indiatoday.in aajtak.in abplive.com zeenews.india.com republicworld.com timesnownews.com firstpost.com theprint.in
        scroll.in thewire.in livemint.com economictimes.indiatimes.com business-standard.com moneycontrol.com financialexpress.com
        deccanherald.com thehindubusinessline.com telegraphindia.com tribuneindia.com mid-day.com dnaindia.com
        medium.com substack.com news.ycombinator.com techcrunch.com theverge.com wired.com arstechnica.com engadget.com mashable.com
        gizmodo.com cnet.com zdnet.com venturebeat.com thenextweb.com 9to5mac.com 9to5google.com macrumors.com androidauthority.com
        gsmarena.com xda-developers.com slashdot.org lobste.rs theregister.com bleepingcomputer.com krebsonsecurity.com
        espn.com espncricinfo.com cricbuzz.com sportstar.thehindu.com skysports.com bleacherreport.com theathletic.com
        goal.com 90min.com transfermarkt.com fotmob.com sofascore.com flashscore.com livescore.com nba.com nfl.com mlb.com nhl.com
        formula1.com motorsport.com autosport.com iplt20.com bcci.tv icc-cricket.com
        vice.com vox.com slate.com salon.com huffpost.com buzzfeednews.com axios.com politico.com thehill.com theatlantic.com newyorker.com
        time.com newsweek.com forbes.com fortune.com businessinsider.com inc.com fastcompany.com hbr.org
        """,
    "Music & Audio": """
        spotify.com open.spotify.com music.youtube.com music.apple.com soundcloud.com bandcamp.com deezer.com tidal.com pandora.com
        amazon.com/music music.amazon.com qobuz.com napster.com audiomack.com mixcloud.com last.fm genius.com azlyrics.com musixmatch.com
        gaana.com jiosaavn.com saavn.com wynk.in hungama.com resso.com raaga.com spotify_app
        radio.net tunein.com iheart.com siriusxm.com audible.com librivox.org podcasts.apple.com podcasts.google.com pocketcasts.com
        overcast.fm castbox.fm stitcher.com anchor.fm podcasters.spotify.com
        beatport.com traxsource.com splice.com loopcloud.com soundtrap.com bandlab.com soundation.com
        spotify itunes apple_music musicbee foobar2000 winamp aimp vlc groove_music amazon_music tidal deezer youtube_music
        audacity reaper flstudio fl64 ableton_live abletonlive logic_pro garageband cubase studio_one pro_tools bitwig reason
        """,
    "E-Commerce & Shopping": """
        amazon.com amazon.in amazon.co.uk amazon.de amazon.ca amazon.com.au amazon.co.jp flipkart.com myntra.com ajio.com meesho.com
        nykaa.com tatacliq.com snapdeal.com shopclues.com paytmmall.com jiomart.com bigbasket.com blinkit.com zepto.com instamart.com
        swiggy.com/instamart dunzo.com firstcry.com lenskart.com pepperfry.com urbanladder.com ikea.com purplle.com mamaearth.in
        boat-lifestyle.com croma.com reliancedigital.com vijaysales.com
        ebay.com etsy.com aliexpress.com alibaba.com temu.com shein.com wish.com walmart.com target.com costco.com bestbuy.com
        homedepot.com lowes.com wayfair.com overstock.com newegg.com bhphotovideo.com macys.com nordstrom.com kohls.com gap.com
        zara.com hm.com uniqlo.com nike.com adidas.com puma.com asos.com zalando.com boohoo.com prettylittlething.com
        shopify.com myshopify.com bigcommerce.com woocommerce.com gumroad.com
        shop.app wish.com groupon.com slickdeals.net retailmenot.com honey.com rakuten.com dealnews.com cashkaro.com desidime.com
        mysmartprice.com pricebaba.com 91mobiles.com camelcamelcamel.com
        olx.in olx.com quikr.com craigslist.org mercari.com poshmark.com depop.com vinted.com offerup.com carousell.com
        """,
    "Food & Delivery": """
        zomato.com swiggy.com ubereats.com doordash.com grubhub.com postmates.com deliveroo.com justeat.com just-eat.co.uk foodpanda.com
        dominos.co.in dominos.com pizzahut.com mcdonalds.com kfc.com burgerking.com subway.com starbucks.com dunkindonuts.com
        eatsure.com magicpin.in box8.in fassos.com faasos.in behrouzbiryani.com freshmenu.com rebelfoods.com
        yelp.com opentable.com tripadvisor.com/restaurants dineout.co.in eazydiner.com
        allrecipes.com epicurious.com foodnetwork.com bonappetit.com seriouseats.com tasty.co delish.com simplyrecipes.com
        hebbarskitchen.com archanaskitchen.com tarladalal.com vegrecipesofindia.com cookpad.com yummly.com
        hellofresh.com blueapron.com instacart.com gopuff.com
        """,
    "Travel & Navigation": """
        maps.google.com google.com/maps maps.apple.com waze.com openstreetmap.org here.com mapquest.com mappls.com
        booking.com agoda.com expedia.com hotels.com kayak.com skyscanner.com skyscanner.co.in momondo.com tripadvisor.com trivago.com
        airbnb.com vrbo.com hostelworld.com oyorooms.com oyo.com treebo.com fabhotels.com zostel.com
        makemytrip.com goibibo.com cleartrip.com yatra.com ixigo.com easemytrip.com thomascook.in
        irctc.co.in indianrailways.gov.in railyatri.in confirmtkt.com redbus.in abhibus.com
        uber.com olacabs.com ola.com lyft.com bolt.eu grab.com rapido.bike blablacar.com
        flightradar24.com flightaware.com seatguru.com seat61.com rome2rio.com wanderlog.com
        lonelyplanet.com nomadlist.com atlasobscura.com tripit.com
        emirates.com qatarairways.com singaporeair.com lufthansa.com britishairways.com airindia.com goindigo.in spicejet.com
        google_maps googleearth waze here_wego
        """,
    "Finance & Banking": """
        paypal.com venmo.com cash.app wise.com revolut.com monzo.com chime.com sofi.com stripe.com squareup.com
        zerodha.com kite.zerodha.com groww.in upstox.com angelone.in angelbroking.com icicidirect.com hdfcsec.com 5paisa.com
        kotaksecurities.com sharekhan.com dhan.co fyers.in paytmmoney.com smallcase.com coin.zerodha.com kuvera.in
        moneycontrol.com screener.in tickertape.in trendlyne.com nseindia.com bseindia.com sebi.gov.in rbi.org.in
        tradingview.com investing.com finance.yahoo.com marketwatch.com seekingalpha.com morningstar.com bloomberg.com/markets
        robinhood.com webull.com etrade.com schwab.com fidelity.com vanguard.com tdameritrade.com interactivebrokers.com
        coinbase.com binance.com kraken.com gemini.com wazirx.com coindcx.com bitbns.com zebpay.com mudrex.com
        coinmarketcap.com coingecko.com etherscan.io blockchain.com metamask.io opensea.io uniswap.org
        phonepe.com paytm.com gpay.google.com pay.google.com bhimupi.org mobikwik.com freecharge.in amazonpay.in cred.club
        hdfcbank.com icicibank.com sbi.co.in onlinesbi.sbi axisbank.com kotak.com yesbank.in pnbindia.in bankofbaroda.in
        indusind.com idfcfirstbank.com federalbank.co.in canarabank.com unionbankofindia.co.in
        chase.com bankofamerica.com wellsfargo.com citi.com capitalone.com americanexpress.com discover.com usbank.com
        hsbc.com barclays.co.uk lloydsbank.com natwest.com santander.com
        mint.com ynab.com personalcapital.com splitwise.com walnut.money moneyview.in cleartax.in taxbuddy.com incometax.gov.in
        policybazaar.com acko.com digit.in coverfox.com lic.in licindia.in
        tally quickbooks tallyprime moneymanager gnucash
        """,
    "Games": """
        store.steampowered.com steampowered.com steamcommunity.com steamdb.info epicgames.com store.epicgames.com gog.com itch.io
        humblebundle.com greenmangaming.com fanatical.com g2a.com instant-gaming.net battle.net blizzard.com ea.com origin.com
        ubisoft.com store.ubi.com riotgames.com leagueoflegends.com playvalorant.com op.gg u.gg mobalytics.gg tracker.gg
        dotabuff.com opendota.com hltv.org faceit.com esl.com liquipedia.net twitch.tv/directory/game
        roblox.com minecraft.net curseforge.com modrinth.com nexusmods.com moddb.com planetminecraft.com
        poki.com miniclip.com crazygames.com y8.com kongregate.com newgrounds.com armorgames.com addictinggames.com friv.com
        chess.com lichess.org chesstempo.com 2048game.com wordle.com nytimes.com/games skribbl.io gartic.io agar.io slither.io krunker.io
        shellshock.io surviv.io zombs.io diep.io paper-io.com bonk.io
        coolmathgames.com cool-math-games.com geoguessr.com
        bgmi pubg freefire codm callofduty fortnite valorant genshinimpact honkaistarrail wuthering_waves
        steam steamwebhelper epicgameslauncher valorant-win64-shipping fortniteclient-win64-shipping minecraft minecraftlauncher
        javaw robloxplayerbeta robloxplayer leagueclient league_of_legends riotclientservices riotclientux battle.net battlenet
        dota2 csgo cs2 gta5 gtav rdr2 eldenring cyberpunk2077 witcher3 skyrim fallout4 overwatch overwatch2 apexlegends r5apex
        rocketleague destiny2 warframe rainbowsix rainbowsix_vulkan escapefromtarkov amongus terraria stardewvalley hades
        eadesktop origin ubisoftconnect upc uplay gog_galaxy galaxyclient xboxapp xbox gamebar geforcenow nvidia_geforce_experience
        bluestacks ldplayer nox msi_app_player gameloop memu
        """,
    "Sports": """
        espn.com espncricinfo.com cricbuzz.com iplt20.com bcci.tv icc-cricket.com sportstar.thehindu.com skysports.com bleacherreport.com
        theathletic.com goal.com 90min.com transfermarkt.com fotmob.com sofascore.com flashscore.com livescore.com onefootball.com
        nba.com nfl.com mlb.com nhl.com mls.com premierleague.com uefa.com fifa.com laliga.com bundesliga.com legaseriea.it
        formula1.com motogp.com motorsport.com autosport.com fantasy.premierleague.com dream11.com mpl.live my11circle.com fanfight.com
        olympics.com wimbledon.com atptour.com wtatennis.com usopen.org rolandgarros.com pgatour.com masters.com
        ufc.com wwe.com tapology.com sherdog.com boxrec.com
        strava.com garmin.com/connect runkeeper.com komoot.com alltrails.com mapmyrun.com
        """,
    "Health & Fitness": """
        strava.com myfitnesspal.com fitbit.com garmin.com/connect whoop.com oura.com cult.fit healthifyme.com fittr.com
        practo.com 1mg.com pharmeasy.in netmeds.com apollopharmacy.in tata1mg.com medlife.com lybrate.com docsapp.in mfine.co
        healthline.com webmd.com mayoclinic.org clevelandclinic.org nhs.uk medlineplus.gov nih.gov cdc.gov who.int
        verywellhealth.com everydayhealth.com medicalnewstoday.com drugs.com goodrx.com
        calm.com headspace.com insighttimer.com wakingup.com ten-percent-happier.com betterhelp.com talkspace.com
        yoga-international.com glo.com downdogapp.com peloton.com onepeloton.com nike.com/ntc fitnessblender.com
        bodybuilding.com muscleandstrength.com t-nation.com examine.com
        noom.com weightwatchers.com lifesum.com cronometer.com fatsecret.com
        sleepcycle sleepscore calm headspace myfitnesspal
        """,
    "Business": """
        linkedin.com naukri.com indeed.com glassdoor.com monster.com ziprecruiter.com wellfound.com angel.co foundit.in shine.com
        internshala.com apna.co workindia.in instahyre.com hirist.com cutshort.io iimjobs.com
        salesforce.com hubspot.com zoho.com pipedrive.com freshworks.com freshdesk.com zendesk.com intercom.com drift.com
        mailchimp.com sendinblue.com brevo.com klaviyo.com convertkit.com constantcontact.com activecampaign.com
        semrush.com ahrefs.com moz.com similarweb.com buzzsumo.com hotjar.com mixpanel.com amplitude.com segment.com
        analytics.google.com tagmanager.google.com search.google.com/search-console ads.google.com business.facebook.com
        adsmanager.facebook.com ads.tiktok.com ads.linkedin.com ads.twitter.com
        quickbooks.intuit.com xero.com freshbooks.com wave.com zohobooks.com tallysolutions.com gst.gov.in mca.gov.in
        gusto.com rippling.com deel.com remote.com paychex.com adp.com razorpay.com payu.in cashfree.com instamojo.com
        crunchbase.com pitchbook.com angellist.com ycombinator.com producthunt.com indiehackers.com
        upwork.com fiverr.com freelancer.com toptal.com 99designs.com peopleperhour.com guru.com
        docusign.com notion.so/templates slidebean.com pitch.com beautiful.ai prezi.com
        """,
    "Search Engine": """
        google.com google.co.in bing.com duckduckgo.com yahoo.com baidu.com yandex.com yandex.ru search.brave.com ecosia.org startpage.com
        qwant.com swisscows.com searx.be kagi.com you.com neeva.com ask.com aol.com dogpile.com metager.org mojeek.com
        images.google.com scholar.google.com lens.google.com trends.google.com
        """,
    "Tools & Utilities": """
        explorer taskmgr mmc control systemsettings settings snippingtool snip_&_sketch winrar 7zfm 7zg 7-zip everything voidtools
        powertoys autohotkey ccleaner bleachbit sysinternals procexp procmon processhacker hwinfo64 cpuz gpuz crystaldiskinfo
        speccy aida64 msiafterburner rivatuner teamviewer anydesk rustdesk parsec chrome_remote_desktop mstsc vmware virtualbox
        qbittorrent utorrent bittorrent transmission deluge idm internet_download_manager jdownloader freedownloadmanager
        chrome msedge firefox brave opera operagx vivaldi safari arc tor tor_browser chromium librewolf waterfox
        bitwarden 1password lastpass keepass keepassxc dashlane nordpass authy authenticator
        nordvpn expressvpn protonvpn surfshark mullvad windscribe openvpn wireguard cloudflare_warp tailscale
        speedtest.net fast.com downdetector.com whatismyip.com ping.eu virustotal.com
        wetransfer.com send.google.com smash.com file.io filemail.com gofile.io transfer.sh
        tinyurl.com bit.ly t.co goo.gl shorturl.at rebrand.ly
        peersive
        """,
    "Weather": """
        weather.com accuweather.com windy.com wunderground.com weather.gov metoffice.gov.uk bbc.com/weather meteoblue.com yr.no
        imd.gov.in mausam.imd.gov.in ventusky.com openweathermap.org darksky.net weatherbug.com timeanddate.com/weather
        """,
    "Government & Civic": """
        gov.in india.gov.in digilocker.gov.in uidai.gov.in incometax.gov.in incometaxindiaefiling.gov.in gst.gov.in epfindia.gov.in
        passportindia.gov.in parivahan.gov.in mparivahan.com umang.gov.in mygov.in pmindia.gov.in rbi.org.in eci.gov.in nvsp.in
        irs.gov usa.gov ssa.gov uscis.gov state.gov whitehouse.gov congress.gov gov.uk nhs.uk hmrc.gov.uk service.gov.uk
        europa.eu ec.europa.eu un.org worldbank.org imf.org
        """,
    "Books & Reference": """
        goodreads.com amazon.com/kindle kindle.amazon.com read.amazon.com audible.com scribd.com everand.com kobo.com books.google.com
        archive.org gutenberg.org openlibrary.org libgen.is z-lib.org standardebooks.org wattpad.com royalroad.com archiveofourown.org
        fanfiction.net webnovel.com scribblehub.com radiantcrafts.com storytel.com bookbub.com librarything.com
        wikipedia.org britannica.com merriam-webster.com dictionary.com thesaurus.com etymonline.com wiktionary.org
        sparknotes.com shmoop.com cliffsnotes.com litcharts.com
        kindle calibre sumatrapdf okular zathura foliate
        """,
    "Photography": """
        flickr.com 500px.com unsplash.com pexels.com pixabay.com smugmug.com photobucket.com imgur.com instagram.com/explore
        lightroom lightroomclassic capture_one darktable rawtherapee dxo_photolab on1 luminar affinityphoto photoscape
        googlephotos photos.google.com icloud.com/photos amazon.com/photos
        dpreview.com petapixel.com fstoppers.com digitalcameraworld.com photographylife.com
        """,
    "Art & Design": """
        deviantart.com artstation.com behance.net dribbble.com pixiv.net cara.app newgrounds.com inkblot.art society6.com redbubble.com
        saatchiart.com artsy.net metmuseum.org louvre.fr artsandculture.google.com
        procreate clipstudiopaint krita medibang sketchbook paint.net mspaint gimp aseprite pyxeledit
        """,
    "Lifestyle": """
        pinterest.com buzzfeed.com bustle.com refinery29.com popsugar.com cosmopolitan.com vogue.com elle.com harpersbazaar.com gq.com
        thekitchn.com apartmenttherapy.com houzz.com dwell.com architecturaldigest.com
        etsy.com/inspiration pinterest.com/ideas thespruce.com wikihow.com lifehacker.com instructables.com
        astrosage.com astrology.com cafeastrology.com horoscope.com costarastrology.com co-star.com thepattern.com
        meetup.com eventbrite.com bookmyshow.com paytm.com/movies insider.in townscript.com
        urbancompany.com urbanclap.com housejoy.in
        petco.com chewy.com petsmart.com supertails.com heads-up-for-tails.com
        """,
    "Real Estate": """
        99acres.com magicbricks.com housing.com nobroker.in commonfloor.com squareyards.com proptiger.com makaan.com sulekha.com
        zillow.com realtor.com redfin.com trulia.com apartments.com rightmove.co.uk zoopla.co.uk idealista.com
        """,
}
