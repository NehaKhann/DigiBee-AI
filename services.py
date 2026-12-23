"""Profile catalogue and source provenance. No client websites are queried at runtime."""
D="https://digibee.com.my/"
K="https://www.klfreelancedesigner.com/"
WEB=D+"website-design-development/"
APP=D+"web-application-development/"
AI=D+"ai-integration-mobile-apps/"
STORE=D+"e-commerce-web-development/"
SEO=D+"seo-services/"
SOCIAL=D+"social-media-marketing/"
SOL=D+"solutions/"
DESIGN=K+"freelance-web-design-services-kl/"
WP=K+"wordpress-web-design-kl/"
SHOP=K+"ecommerce-website-malaysia/"
SEARCH=K+"seo-services-kuala-lumpur/"
ADS=K+"google-ads-management-malaysia/"
MEDIA=K+"social-media-marketing-kl/"
CARE=K+"website-maintenance-malaysia/"
CHAIN=K+"blockchain-development-malaysia/"

CATALOG={}


def add(group,url,checks,names):
    for name in names.split("|"):
        CATALOG[name]=(group,url,checks.split())


group="Website design & development"
add(group,WEB,"mobile access action heading","Website development|Website design|Responsive web design|UI/UX design & interactive prototypes|Custom CMS development|Website analysis")
add(group,WEB,"mobile","Mobile-first layouts")
add(group,WEB,"access","Accessibility improvements")
add(group,WEB,"performance","Core Web Vitals optimisation")
add(group,D,"mobile action","Custom PHP development")
add(group,DESIGN,"mobile access action heading","Business websites|Website redesign|Landing page design|Conversion design|Brand-aligned web design")
group="WordPress & support"
add(group,WP,"wordpress","WordPress|WordPress website development")
add(group,WP,"wp_speed","WordPress performance optimisation")
add(group,WP,"wp_seo","WordPress SEO setup")
add(group,WP,"action","WhatsApp integration|Phone & contact form integration")
add(group,WP,"review","Google Analytics setup|Google Search Console setup|CMS training|Google site submission")
add(group,CARE,"maintenance performance","Website maintenance|Website support & repairs")
add(group,CARE,"http","SSL setup & support")
add(group,CARE,"seo","Broken link & SEO health checks")
add(group,CARE,"performance","Performance reviews")
add(group,CARE,"performance","Image optimisation|Caching optimisation")
add(group,CARE,"review","WordPress core updates|Theme & plugin maintenance|Backups & restoration|Security monitoring & malware scanning|Firewall & login protection|Spam prevention|Malware cleanup & site hardening|Uptime monitoring|Database optimisation|Content updates|Form & email troubleshooting|Hosting & PHP troubleshooting|Monthly maintenance reports")
group="E-commerce"
add(group,STORE,"shop","E-commerce|B2B online stores|B2C online stores|Mobile storefront design")
add(group,STORE,"product","Product SEO|Product schema markup")
add(group,SHOP,"woo","WooCommerce development")
add(group,STORE,"orders","Payment gateway integration|Inventory & order management")
add(group,SHOP,"orders","FPX and card payments|E-wallet integration|Mobile checkout optimisation|WhatsApp ordering")
add(group,SHOP,"review","Shipping & delivery setup|Courier integration|Product catalogue & bulk imports|Discount codes|Email capture|Abandoned cart reminders|Product reviews|Store analytics & training|Store policy pages|Test orders & checkout testing")
group="SEO & search visibility"
add(group,SEO,"seo","SEO|Technical SEO audit|SEO consulting|Content planning|Content marketing")
add(group,SEO,"schema","AI search optimisation (GEO)|Structured data setup")
add(group,SEARCH,"seo","Internal linking & heading optimisation")
add(group,SEARCH,"access","Image alt text optimisation")
add(group,SEARCH,"seo","On-page SEO|Technical SEO|Content optimisation|Ongoing SEO support")
add(group,SEO,"local","Local SEO|Google Business Profile optimisation")
add(group,SEO,"review","Keyword research & mapping|SEO reporting & analysis")
add(group,SEARCH,"review","Local keyword research|Link building|Sitemap setup|Crawling & indexing review|Google Maps & review management")
group="Marketing & advertising"
add(group,D+"services/","social action","Digital marketing")
add(group,SOCIAL,"social","Social media marketing|Social media strategy|Short video production|Social content creation")
add(group,MEDIA,"social","Content calendars|Facebook marketing|Instagram marketing|TikTok marketing|LinkedIn marketing|YouTube marketing")
add(group,MEDIA,"review","Community management|Social campaign reporting & optimisation")
add(group,MEDIA,"action","Paid social advertising|Facebook Ads|Instagram Ads|TikTok Ads|WhatsApp Business marketing")
add(group,SOCIAL,"action","Meta Ads")
add(group,ADS,"action mobile","Google Ads management|Search campaigns|Local & call campaigns|Display advertising|Remarketing|Performance Max|Shopping campaigns|Landing page optimisation")
add(group,ADS,"review","Google Ads account audits & setup|Competitor & keyword research|Ad copy & extensions|Conversion tracking|Budget & bid optimisation|Ad performance reporting")
group="Applications & integrations"
add(group,APP,"workflow","Web application development|Custom portals|CRM development|Dashboard development & reporting|Custom plugins|API integration")
add(group,APP,"booking","Booking systems")
add(group,APP,"education","Learning management systems")
add(group,APP,"hospital","Hospital information systems")
add(group,APP,"review","Application architecture|App wireframes & UX")
group="AI & mobile"
add(group,AI,"support workflow","AI integration")
add(group,AI,"support","AI chatbots|WhatsApp automation|Automated lead capture & customer replies")
add(group,AI,"workflow","Workflow automation")
add(group,AI,"review","AI content tools|AI image tools")
add(group,AI,"app","Mobile app development|iOS app development|Android app development")
group="Industry solutions"
add(group,SOL,"hotel","BeeHive hotel management")
add(group,SOL,"travel","Travel Bee tourism platform")
add(group,SOL,"venue","VenueBee venue management")
add(group,SOL,"workflow","CRMBee customer relationship management")
add(group,SOL,"hotel","Multilingual hotel chatbot|Hotel complaint routing|Hotel occupancy & revenue dashboards|Guest sentiment analysis")
add(group,SOL,"travel","AI travel assistants|Hotel & travel reservations")
add(group,SOL,"venue","Venue reservations|Event invitations & guest registration|Venue analytics & customer engagement")
add(group,SOL,"review","CRM project & task management|Proposal & invoice management|Expense & payment tracking")
group="Blockchain & Web3"
add(group,CHAIN,"blockchain","Blockchain development|Blockchain consulting & planning|Smart contract development|dApp development|Web3 websites|Token integration|Wallet integration|NFT & collectible platforms|Minting pages & galleries|Blockchain app maintenance & upgrades")


def names(value):
    unique={}
    for item in value.replace("\n",",").split(","):
        if item.strip():
            unique.setdefault(item.strip().casefold(),item.strip())
    return list(unique.values())


def options(profile):
    saved=names(profile["services"])
    items=[*CATALOG,*saved] if profile["company"]=="DigiBee" else saved
    disabled={s.casefold() for s in profile.get("disabled",[])}
    unique={}
    for item in items:
        if item=="WordPress website development" and profile["company"]=="DigiBee":
            continue
        if item.casefold() not in disabled:
            unique.setdefault(item.casefold(),item)
    return list(unique.values())


def label(name):
    return f"{CATALOG[name][0]} · {name}" if name in CATALOG else f"Custom · {name}"


def checks(name):
    return CATALOG.get(name,("","",["custom"]))[2]


def prioritize(rows,offers):
    """Order already matched businesses before the limit, never expand industry or area."""
    interests={c for offer in offers for c in checks(offer)}
    def priority(row):
        tags=set(row.get("listing_signals","").split())
        fit=len(interests & tags)
        context=" ".join(str(row.get(k,"")) for k in ("name","website","source")).casefold()
        for kind,words in {"hotel":("hotel","resort","guesthouse"),"venue":("venue","events"),
                           "travel":("travel","tours"),"shop":("shop","store","boutique"),
                           "wordpress":("wordpress.com",),"social":("instagram.com","facebook.com"),
                           "hospital":("hospital",),"education":("school","academy"),
                           "blockchain":("blockchain","web3"),"app":("apps.apple.com","play.google.com")}.items():
            if kind in interests and any(term in context for term in words):
                fit+=1
        fit+=sum(name.casefold() in context for name in offers if name not in CATALOG)
        if "support" in interests and row.get("whatsapp_link"):
            fit+=1
        if "action" in interests and row.get("phone"):
            fit+=1
        return (bool(row.get("website")),fit)
    return sorted(rows,key=priority,reverse=True)
