"""Load Black Friday 2026 products: electronics plus toys, home, kitchen and apparel.

Every product is either a current pick on a reputable best-of list (RTINGS, Engadget,
Tom's Guide, TechRadar, GearLab, America's Test Kitchen, ...) or named as a top seller in
Black Friday / holiday 2025 sales reports (Adobe Analytics), checked 2026-11-11. The source
URL for each product is stored in Product.attributes['blackfriday_2026']['evidence'].
Fairphone is the one exception: it is on the list because the ticket asked for it.

Prices are typical US list prices as of Nov 2026; None where we could not confirm one.

A product's grade comes from its parent company, so this command does not score anything;
it prints which products have a graded parent and which parents still need scoring.

    manage.py load_products_blackfriday           # add / update the list
    manage.py load_products_blackfriday --prune   # also delete blackfriday_2026 rows not in the list
"""
from django.core.management.base import BaseCommand
from django.db.models import Count
from core.models import Company, Product

SOURCE = 'blackfriday_2026'

# Parent companies that may not be in the DB yet (name, ticker, sector).
# Brands owned by companies already in the DB use the existing DB name in PRODUCTS below,
# e.g. "HP Inc.", "Whirlpool Corp.", "Nike, Inc." -- do not add those here.
NEW_COMPANIES = [
    ("Sony Group", "SONY", "Technology"),
    ("LG Electronics", "066570.KS", "Technology"),
    ("Lenovo Group", "0992.HK", "Technology"),           # Motorola phones
    ("Bose", None, "Technology"),
    ("Sonos", "SONO", "Technology"),
    ("Nintendo", "7974.T", "Technology"),
    ("Valve Corporation", None, "Technology"),
    ("Canon", "7751.T", "Technology"),
    ("Roku", "ROKU", "Technology"),
    ("TCL Electronics", "1070.HK", "Technology"),
    ("Hisense", None, "Technology"),
    ("Logitech", "LOGI", "Technology"),
    ("ASUSTeK Computer", "2357.TW", "Technology"),
    ("Fairphone", None, "Technology"),
    ("Oura", None, "Technology"),
    ("Signify", "LIGHT.AS", "Technology"),               # Philips Hue (Signify, not Philips)
    ("Dyson", None, "Consumer Discretionary"),
    ("SharkNinja", "SN", "Consumer Discretionary"),      # Shark, Ninja
    ("Instant Brands", None, "Consumer Discretionary"),
    ("Breville Group", "BRG.AX", "Consumer Discretionary"),
    ("Vitamix", None, "Consumer Discretionary"),
    ("Vesync", None, "Consumer Discretionary"),           # Cosori
    ("Therabody", None, "Consumer Discretionary"),
    ("YETI Holdings", "YETI", "Consumer Discretionary"),
    ("Pacific Market International", None, "Consumer Discretionary"),  # Stanley drinkware (not Stanley Black & Decker)
    ("Helen of Troy", "HELE", "Consumer Discretionary"),  # Hydro Flask
    ("Trove Brands", None, "Consumer Discretionary"),     # Owala
    ("LEGO Group", None, "Consumer Discretionary"),
    ("Mattel", "MAT", "Consumer Discretionary"),          # also Fisher-Price, Hot Wheels, UNO
    ("Spin Master", "TOY.TO", "Consumer Discretionary"),
    ("Zuru", None, "Consumer Discretionary"),             # Mini Brands
    ("The Pokemon Company", None, "Consumer Discretionary"),
    ("Jellycat", None, "Consumer Discretionary"),
    ("Patagonia", None, "Apparel"),
    ("Columbia Sportswear", "COLM", "Apparel"),
    ("Carhartt", None, "Apparel"),
]

ADOBE_BF25 = "https://gamesbeat.com/black-friday-online-sales-finals-11-8b-spent-up-9-1-adobe/"
ADOBE_BF25_STANDOUTS = "https://www.sgieurope.com/retail/black-friday-us-online-sales-hit-record-118-billion/118341.article"
ADOBE_CM25 = "https://news.adobe.com/news/2025/12/adobe-cyber-monday-hits-record"
ADOBE_SEASON25 = "https://news.adobe.com/news/2026/01/adobe-holiday-shopping-season"
ADOBE_FORECAST26 = "https://news.adobe.com/news/2026/09/adobe-us-holiday-shopping-season-to-hit-record"
TG_AWARDS = "https://www.tomsguide.com/tvs/toms-guide-awards-2026"
ENG_STREAM = "https://www.engadget.com/best-streaming-devices-media-players-123021395.html"
ENG_LAPTOPS = "https://www.engadget.com/best-laptops-120008636.html"
ENG_EARBUDS = "https://www.engadget.com/best-wireless-earbuds-120058222.html"
ENG_HEADPHONES = "https://www.engadget.com/best-headphones-150030794.html"
ENG_SMARTHOME = "https://www.engadget.com/best-smart-home-devices-154557162.html"
ENG_AIRFRYER = "https://engadget.com/best-air-fryers-133047180.html"
TG_DOORBELL = "https://www.tomsguide.com/us/best-video-doorbells,review-4468.html"
TG_ESPRESSO = "https://tomsguide.com/best-picks/best-espresso-machines"
TASTE_STANLEY_YETI = "https://tasteofhome.com/?p=2028732"
CLEVERHIKER_FLEECE = "https://www.cleverhiker.com/best-fleece-jackets"
CNN_LEGGINGS = "https://amp.cnn.com/cnn/cnn-underscored/reviews/best-workout-leggings"
RUNREPEAT_CLASSIC = "https://runrepeat.com/ranking/rankings-of-classic-sneakers"

# (product_name, brand_name, company_name, category, typical_price, evidence_url)
# company_name must match either an existing DB name or a NEW_COMPANIES name
PRODUCTS = [
    # === TVS ===
    ("LG C6 65-inch OLED TV", "LG", "LG Electronics", "tvs", 2699.99, TG_AWARDS),
    ("Samsung S90H 65-inch OLED TV", "Samsung", "Samsung", "tvs", 2697.99, TG_AWARDS),
    ("Sony BRAVIA 8 II 65-inch OLED TV", "Sony", "Sony Group", "tvs", 2799.99, "https://rtings.com/tv/reviews/best/brands"),
    ("TCL QM7K 65-inch QD-Mini LED TV", "TCL", "TCL Electronics", "tvs", 999.99, "https://www.rtings.com/tv/reviews/best/by-type/led-lcd"),
    ("TCL QM6K 55-inch 4K TV", "TCL", "TCL Electronics", "tvs", None, "https://www.rtings.com/tv/reviews/best/cheap"),
    ("Hisense U8QG 65-inch Mini-LED TV", "Hisense", "Hisense", "tvs", None, "https://rtings.com/tv/reviews/best/brands"),
    ("Roku Pro Series 65-inch QLED TV", "Roku", "Roku", "tvs", 899.99, "https://www.tomsguide.com/best-picks/best-budget-tvs"),

    # === STREAMING ===
    ("Roku Streaming Stick Plus", "Roku", "Roku", "streaming", 39.99, ENG_STREAM),
    ("Roku Streaming Stick", "Roku", "Roku", "streaming", None, ENG_STREAM),
    ("Roku Ultra", "Roku", "Roku", "streaming", 99.99, ENG_STREAM),
    ("Fire TV Stick 4K Max", "Fire TV", "Amazon", "streaming", 59.99, ENG_STREAM),
    ("Fire TV Stick HD", "Fire TV", "Amazon", "streaming", None, ENG_STREAM),
    ("Google TV Streamer", "Google", "Alphabet (Google)", "streaming", 99.99, ENG_STREAM),
    ("Apple TV 4K", "Apple TV", "Apple", "streaming", 129.00, ENG_STREAM),

    # === SPEAKERS ===
    ("Sonos Arc Ultra Soundbar", "Sonos", "Sonos", "speakers", 999.00, "https://www.rtings.com/soundbar/reviews/sonos"),
    ("Sonos Era 100", "Sonos", "Sonos", "speakers", 199.00, ENG_SMARTHOME),
    ("JBL Flip 7 Bluetooth Speaker", "JBL", "Samsung", "speakers", 149.95, "https://soundguys.com/waterproof-speakers-8214"),
    ("JBL Charge 6 Bluetooth Speaker", "JBL", "Samsung", "speakers", 199.95, "https://soundguys.com/waterproof-speakers-8214"),
    ("Bose SoundLink Flex (2nd Gen)", "Bose", "Bose", "speakers", 149.00, "https://www.techgearlab.com/topics/audio/best-bluetooth-speaker"),

    # === LAPTOPS & COMPUTERS ===
    ("MacBook Air 13-inch (M5)", "MacBook", "Apple", "laptops", 1099.00, ENG_LAPTOPS),
    ("MacBook Pro 14-inch (M5)", "MacBook", "Apple", "laptops", None, ENG_LAPTOPS),
    ("MacBook Neo", "MacBook", "Apple", "laptops", None, ENG_LAPTOPS),
    ("HP OmniBook Ultra 14", "HP", "HP Inc.", "laptops", None, ENG_LAPTOPS),
    ("ASUS ROG Zephyrus G14", "ASUS", "ASUSTeK Computer", "laptops", None, ENG_LAPTOPS),
    ("Dell 14 Plus Laptop", "Dell", "Dell", "laptops", 849.99, "https://www.techradar.com/au/news/the-best-dell-laptops"),
    ("Mac mini (M6)", "Mac", "Apple", "computers", 899.00, "https://www.techrepublic.com/article/news-mac-mini-m6-cheat-sheet/"),

    # === COMPUTER ACCESSORIES ===
    ("Logitech MX Master 4 Mouse", "Logitech", "Logitech", "computer_accessories", None, "https://rtings.com/mouse/reviews/logitech/mx-master-4"),
    ("Logitech MX Keys S Keyboard", "Logitech", "Logitech", "computer_accessories", 109.99, "https://www.rtings.com/keyboard/reviews/logitech"),
    ("Logitech G Pro X Superlight 2 Mouse", "Logitech G", "Logitech", "computer_accessories", 159.99, "https://rtings.com/mouse/reviews/logitech"),

    # === PHONES ===
    ("iPhone 17", "iPhone", "Apple", "phones", 899.00, "https://www.techrepublic.com/article/news-apple-older-iphone-price-hikes-2026/"),
    ("Samsung Galaxy S26", "Samsung Galaxy", "Samsung", "phones", 899.99, "https://www.techradar.com/phones/samsung-galaxy-phones/samsung-galaxy-s26-review"),
    ("Google Pixel 11", "Pixel", "Alphabet (Google)", "phones", 899.00, "https://www.techrepublic.com/article/news-google-pixel-11-price/"),
    ("Google Pixel 10a", "Pixel", "Alphabet (Google)", "phones", 499.00, "https://www.androidauthority.com/google-pixel-10a-review-3646672/"),
    ("Motorola Moto G (2026)", "Motorola", "Lenovo Group", "phones", 199.99, "https://www.tomsguide.com/phones/motorola-phones/moto-g-2026-review-the-best-phone-for-less-than-usd200"),
    # Asked for by name in the ticket (not from a best-of list)
    ("Fairphone (Gen. 6)", "Fairphone", "Fairphone", "phones", 599.00, "https://www.expertreviews.co.uk/technology/phones/fairphone-6-review"),

    # === TABLETS & E-READERS ===
    ("iPad (A16)", "iPad", "Apple", "tablets", 349.00, "https://www.tomsguide.com/best-picks/best-tablet"),
    ("iPad Air 11-inch (M4)", "iPad", "Apple", "tablets", None, "https://www.tomsguide.com/best-picks/best-tablet"),
    ("Kindle Paperwhite", "Kindle", "Amazon", "tablets", 159.99, "https://www.tomsguide.com/best-picks/the-best-kindles"),

    # === HEADPHONES ===
    ("AirPods Pro 3", "AirPods", "Apple", "headphones", 249.00, ENG_EARBUDS),
    ("AirPods 5", "AirPods", "Apple", "headphones", 129.00, "https://www.apple.com/newsroom/2026/09/apple-introduces-airpods-5/"),
    ("Sony WH-1000XM6 Headphones", "Sony", "Sony Group", "headphones", 449.99, "https://www.rtings.com/headphones/reviews/best"),
    ("Sony WF-1000XM6 Earbuds", "Sony", "Sony Group", "headphones", 329.99, "https://www.tomsguide.com/audio/earbuds/sony-wf-1000xm6-review"),
    ("Bose QuietComfort Ultra Headphones (2nd Gen)", "Bose", "Bose", "headphones", 449.00, ENG_HEADPHONES),
    ("Bose QuietComfort Ultra Earbuds (2nd Gen)", "Bose", "Bose", "headphones", 299.00, ENG_EARBUDS),
    ("Samsung Galaxy Buds4 Pro", "Samsung Galaxy", "Samsung", "headphones", 249.99, "https://tomsguide.com/audio/earbuds/samsung-galaxy-buds-4-pro-review"),
    ("Google Pixel Buds Pro 2", "Pixel", "Alphabet (Google)", "headphones", 229.00, ENG_EARBUDS),
    ("JBL Live 780NC Headphones", "JBL", "Samsung", "headphones", None, "https://www.rtings.com/headphones/reviews/best/headphones"),

    # === GAMING ===
    ("Nintendo Switch 2", "Nintendo Switch", "Nintendo", "gaming", 499.99, ADOBE_BF25_STANDOUTS),
    ("PlayStation 5 Console", "PlayStation", "Sony Group", "gaming", None, ADOBE_CM25),
    ("PlayStation Portal", "PlayStation", "Sony Group", "gaming", 199.99, ADOBE_CM25),
    ("Xbox Series X", "Xbox", "Microsoft", "gaming", 799.99, "https://www.videogameschronicle.com/news/microsoft-is-raising-the-price-of-xbox-consoles-by-100-150/"),
    ("Steam Deck OLED", "Steam Deck", "Valve Corporation", "gaming", 789.00, "https://www.notebookcheck.net/Steam-Deck-OLED-is-now-300-more-expensive-but-in-stock-again.1308055.0.html"),
    ("Meta Quest 3S", "Meta Quest", "Meta Platforms", "gaming", 349.99, "https://www.meta.com/blog/update-meta-quest-pricing/"),

    # === SMART HOME ===
    ("Echo Show 8 (2025)", "Echo", "Amazon", "smart_home", None, ENG_SMARTHOME),
    ("Google Nest Hub (2nd Gen)", "Google Nest", "Alphabet (Google)", "smart_home", 99.99, ENG_SMARTHOME),
    ("Blink Outdoor 4 Camera", "Blink", "Amazon", "smart_home", 99.99, ENG_SMARTHOME),
    ("Google Nest Doorbell (wired, 3rd gen)", "Google Nest", "Alphabet (Google)", "smart_home", None, TG_DOORBELL),
    ("Philips Hue White and Color Starter Kit", "Philips Hue", "Signify", "smart_home", 199.99, ENG_SMARTHOME),

    # === WEARABLES ===
    ("Apple Watch Series 12", "Apple Watch", "Apple", "wearables", 399.00, "https://www.techrepublic.com/article/news-apple-watch-series-12-galaxy-watch9/"),
    ("Samsung Galaxy Watch9", "Samsung Galaxy", "Samsung", "wearables", None, "https://www.techrepublic.com/article/news-apple-watch-series-12-galaxy-watch9/"),
    ("Google Pixel Watch 5", "Pixel", "Alphabet (Google)", "wearables", 399.00, "https://www.tomsguide.com/wellness/smartwatches/pixel-watch-5-vs-samsung-galaxy-watch-9-5-key-differences-you-need-to-know"),
    ("Fitbit Charge 6", "Fitbit", "Alphabet (Google)", "wearables", 159.95, "https://www.nbcnews.com/select/shopping/best-fitness-tracker-rcna201525"),
    ("Garmin Forerunner 570", "Garmin", "Garmin Ltd.", "wearables", 549.99, "https://nbcnews.com/select/shopping/best-garmin-watch-rcna233494"),
    ("Garmin Venu 4", "Garmin", "Garmin Ltd.", "wearables", 549.99, "https://nbcnews.com/select/shopping/best-garmin-watch-rcna233494"),
    ("Oura Ring 4", "Oura", "Oura", "wearables", 349.00, ADOBE_BF25_STANDOUTS),
    ("Ray-Ban Meta (Gen 2) Smart Glasses", "Ray-Ban Meta", "Meta Platforms", "wearables", 379.00, "https://www.androidcentral.com/wearables/ray-ban-meta-gen-2"),

    # === CAMERAS ===
    ("Sony Alpha a7 V Camera", "Sony", "Sony Group", "cameras", None, "https://www.techradar.com/lists/news/best-mirrorless-camera"),
    ("Sony ZV-E10 II Camera", "Sony", "Sony Group", "cameras", 999.99, "https://www.engadget.com/best-vlogging-camera-151603452.html"),
    ("Canon EOS R50 Camera", "Canon", "Canon", "cameras", 679.99, "https://www.tomsguide.com/us/best-mirrorless-cameras,review-2221.html"),

    # === KITCHEN ===
    ("KitchenAid Artisan Stand Mixer", "KitchenAid", "Whirlpool Corp.", "kitchen", 449.99, ADOBE_BF25),
    ("Ninja Foodi DualZone Air Fryer", "Ninja", "SharkNinja", "kitchen", 179.99, ENG_AIRFRYER),
    ("Instant Vortex Plus Air Fryer", "Instant", "Instant Brands", "kitchen", 129.99, ENG_AIRFRYER),
    ("Cosori 6-Quart 9-in-1 Air Fryer", "Cosori", "Vesync", "kitchen", None, ENG_AIRFRYER),
    ("Instant Pot Duo 6-Quart", "Instant Pot", "Instant Brands", "kitchen", 99.99, "https://tomsguide.com/us/best-instant-pot,review-5887.html"),
    ("Breville Barista Express Espresso Machine", "Breville", "Breville Group", "kitchen", 699.95, TG_ESPRESSO),
    ("Breville Bambino Espresso Machine", "Breville", "Breville Group", "kitchen", 299.95, TG_ESPRESSO),
    ("Vitamix E310 Explorian Blender", "Vitamix", "Vitamix", "kitchen", 349.95, "https://www.rtings.com/blender/reviews/vitamix/explorian-e310"),

    # === HOME APPLIANCES ===
    ("Dyson V15 Detect Cordless Vacuum", "Dyson", "Dyson", "home_appliances", 749.99, "https://www.engadget.com/best-cordless-vacuum-130007125.html"),
    ("Shark Navigator Lift-Away Vacuum", "Shark", "SharkNinja", "home_appliances", 199.99, "https://www.techradar.com/seasonal-sales/your-amazon-black-friday-sales-guide-65-early-deals-from-usd9-that-im-adding-to-my-shopping-cart"),
    ("Shark PowerDetect 2-in-1 Robot Vacuum and Mop", "Shark", "SharkNinja", "home_appliances", None, "https://www.tomsguide.com/best-picks/the-best-robot-vacuums"),

    # === PERSONAL CARE ===
    ("Dyson Airwrap Multi-Styler", "Dyson", "Dyson", "personal_care", 599.99, ADOBE_FORECAST26),
    ("Shark FlexStyle Air Styling System", "Shark", "SharkNinja", "personal_care", 299.99, "https://amp.cnn.com/cnn/cnn-underscored/reviews/shark-flexstyle-vs-dyson-airwrap"),
    ("Theragun Mini Massage Gun", "Theragun", "Therabody", "personal_care", 199.00, "https://www.techgearlab.com/topics/health-fitness/best-massage-gun"),

    # === DRINKWARE & OUTDOOR ===
    ("Stanley Quencher H2.0 40oz Tumbler", "Stanley", "Pacific Market International", "drinkware", 45.00, TASTE_STANLEY_YETI),
    ("YETI Rambler 20oz Tumbler", "YETI", "YETI Holdings", "drinkware", 38.00, TASTE_STANLEY_YETI),
    ("Hydro Flask 32oz Wide Mouth Bottle", "Hydro Flask", "Helen of Troy", "drinkware", 44.95, "https://gearjunkie.com/camping/best-thermos"),
    ("Owala FreeSip 24oz Water Bottle", "Owala", "Trove Brands", "drinkware", 29.99, "https://treelinereview.com/gearreviews/best-insulated-tumblers"),
    ("YETI Tundra 45 Cooler", "YETI", "YETI Holdings", "outdoor", 325.00, "https://gearjunkie.com/outdoor/best-coolers"),
    ("Coleman Classic Propane 2-Burner Camping Stove", "Coleman", "Newell Brands", "outdoor", None, "https://www.cleverhiker.com/best-camping-stoves"),

    # === TOYS ===
    ("LEGO Classic Large Creative Brick Box", "LEGO", "LEGO Group", "toys", 59.99, ADOBE_BF25),
    ("LEGO Botanicals Flower Bouquet", "LEGO", "LEGO Group", "toys", 59.99, ADOBE_BF25),
    ("LEGO Technic Set", "LEGO", "LEGO Group", "toys", 49.99, ADOBE_BF25),
    ("Hot Wheels Track Set", "Hot Wheels", "Mattel", "toys", 49.99, ADOBE_SEASON25),
    ("Fisher-Price Little People Playset", "Fisher-Price", "Mattel", "toys", None, ADOBE_CM25),
    ("UNO Card Game", "UNO", "Mattel", "toys", 9.99, ADOBE_CM25),
    ("Monopoly Board Game", "Monopoly", "Hasbro Inc.", "toys", 21.99, ADOBE_BF25),
    ("Play-Doh 10-Pack", "Play-Doh", "Hasbro Inc.", "toys", 9.99, ADOBE_CM25),
    ("Nerf Blaster", "Nerf", "Hasbro Inc.", "toys", None, ADOBE_BF25),
    ("PAW Patrol Lookout Tower Playset", "PAW Patrol", "Spin Master", "toys", 69.99, ADOBE_CM25),
    ("Squishmallows 16-inch Plush", "Squishmallows", "Berkshire Hathaway", "toys", None,  # via Jazwares
     "https://business.mammothtimes.com/mammothtimes/article/gnwcq-2025-12-8-the-toy-association-shares-the-top-holiday-toys-of-2025-with-yourupdatetv"),
    ("Mini Brands Capsule", "Mini Brands", "Zuru", "toys", None,
     "https://news.adobe.com/news/2025/10/adobe-us-holiday-shopping-season-cross-250-billion-online-rising-yoy"),
    ("Pokemon TCG Elite Trainer Box", "Pokemon", "The Pokemon Company", "toys", None, ADOBE_BF25),
    ("Jellycat Bashful Bunny Plush", "Jellycat", "Jellycat", "toys", None, ADOBE_FORECAST26),

    # === APPAREL & FOOTWEAR ===
    ("Patagonia Better Sweater Fleece Jacket", "Patagonia", "Patagonia", "apparel", 159.00, CLEVERHIKER_FLEECE),
    ("Patagonia Nano Puff Jacket", "Patagonia", "Patagonia", "apparel", 239.00, "https://www.outdoorgearlab.com/reviews/clothing-mens/insulated-jacket/patagonia-nano-puff-hoody"),
    ("Columbia Steens Mountain 2.0 Full Zip Fleece", "Columbia", "Columbia Sportswear", "apparel", 65.00, CLEVERHIKER_FLEECE),
    ("Carhartt Knit Cuffed Beanie", "Carhartt", "Carhartt", "apparel", 21.99, "https://outdoorgearlab.com/topics/clothing-mens/best-beanie-mens"),
    ("Nike Pegasus 42 Running Shoe", "Nike", "Nike, Inc.", "footwear", 145.00, "https://www.tomsguide.com/wellness/running/nike-pegasus-42-review"),
    ("HOKA Clifton 11 Running Shoe", "HOKA", "Deckers Brands", "footwear", 155.00, "https://www.tomsguide.com/wellness/running/hoka-clifton-11-review"),
    ("Lululemon Align High-Rise Pant", "Lululemon", "Lululemon Athletica", "apparel", None, CNN_LEGGINGS),
    ("UGG Ascot Slipper", "UGG", "Deckers Brands", "footwear", None, "https://www.outdoorgearlab.com/topics/shoes-and-boots/best-slippers"),
    ("Nike Air Force 1 '07", "Nike", "Nike, Inc.", "footwear", None, RUNREPEAT_CLASSIC),
    ("adidas Samba OG", "adidas", "Adidas", "footwear", None, RUNREPEAT_CLASSIC),
    ("Vans Old Skool", "Vans", "VF Corporation", "footwear", None, RUNREPEAT_CLASSIC),
]


def _uri(name):
    return ("https://alonovo.cooperation.org/company/"
            + name.lower().replace(' ', '-').replace('.', '').replace('&', 'and'))


class Command(BaseCommand):
    help = 'Load Black Friday 2026 products (electronics, home, toys, apparel) with parent companies'

    def add_arguments(self, parser):
        parser.add_argument('--prune', action='store_true',
                            help=f"Delete {SOURCE} products that are no longer in PRODUCTS")

    def handle(self, *args, **options):
        # Ensure parent companies exist. If a ticker is already in the DB under another
        # name, reuse that company instead of creating a duplicate.
        companies_created = 0
        alias = {}
        for name, ticker, sector in NEW_COMPANIES:
            if ticker:
                existing = Company.objects.filter(ticker=ticker).exclude(name=name).first()
                if existing:
                    alias[name] = existing
                    self.stdout.write(self.style.WARNING(
                        f"  {name}: ticker {ticker} already belongs to '{existing.name}', using it"))
                    continue
            _, created = Company.objects.get_or_create(
                name=name,
                defaults={'uri': _uri(name), 'ticker': ticker or '', 'sector': sector},
            )
            if created:
                companies_created += 1
                self.stdout.write(f"  Created company: {name} ({ticker or 'private'})")

        company_map = {c.name: c for c in Company.objects.all()}
        company_map.update(alias)

        created_n = updated_n = 0
        keep_ids = set()
        errors = []
        for product_name, brand_name, company_name, category, price, evidence in PRODUCTS:
            company = company_map.get(company_name)
            if not company:
                errors.append(f"Company not found: '{company_name}' (for {product_name})")
                continue
            product, created = Product.objects.get_or_create(
                name=product_name, company=company,
                defaults={'brand_name': brand_name, 'category': category,
                          'typical_price': price, 'source': SOURCE})
            # Keep records from other sources in attributes; only our own key is replaced
            attrs = dict(product.attributes or {})
            attrs[SOURCE] = {'evidence': evidence, 'checked': '2026-11-11'}
            changed = created or (product.brand_name, product.category, product.attributes) != (brand_name, category, attrs) \
                or (product.typical_price is None) != (price is None) \
                or (price is not None and float(product.typical_price) != price)
            if changed:
                product.brand_name, product.category, product.typical_price = brand_name, category, price
                product.attributes = attrs
                product.save()
            keep_ids.add(product.id)
            if created:
                created_n += 1
            elif changed:
                updated_n += 1

        self.stdout.write(self.style.SUCCESS(
            f"\nDone: {created_n} products added, {updated_n} updated, "
            f"{len(keep_ids) - created_n - updated_n} unchanged, {companies_created} companies created"))
        if errors:
            self.stdout.write(self.style.WARNING(f"\n{len(errors)} errors:"))
            for e in errors:
                self.stdout.write(f"  {e}")

        stale = Product.objects.filter(source=SOURCE).exclude(id__in=keep_ids).select_related('company')
        if stale.exists():
            if options['prune'] and not errors:
                self.stdout.write(f"\nDeleting {stale.count()} {SOURCE} products no longer in the list:")
                for p in stale.order_by('category', 'name'):
                    self.stdout.write(f"  - {p.name} ({p.company.name})")
                stale.delete()
            else:
                self.stdout.write(self.style.WARNING(
                    f"\n{stale.count()} {SOURCE} products are not in the list; run with --prune to delete them"
                    + (" (skipped because of errors above)" if errors else "")))

        # Coverage: a product only shows a grade if its parent company has value snapshots
        qs = Product.objects.filter(source=SOURCE).select_related('company').annotate(
            snaps=Count('company__value_snapshots'))
        self.stdout.write(f"\n{SOURCE} products by category:")
        for c in Product.objects.filter(source=SOURCE).values('category').annotate(n=Count('id')).order_by('-n'):
            self.stdout.write(f"  {c['category']:22s} {c['n']}")

        graded = [p for p in qs if p.snaps]
        ungraded = [p for p in qs if not p.snaps]
        self.stdout.write(f"\nParent has grade data: {len(graded)} products; "
                          f"no grade data yet: {len(ungraded)} products")
        need = {}
        for p in ungraded:
            need.setdefault(p.company.name, []).append(p.name)
        if need:
            self.stdout.write("\nParent companies that still need scoring:")
            for name in sorted(need):
                self.stdout.write(f"  {name} ({len(need[name])} products)")
