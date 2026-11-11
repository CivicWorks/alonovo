"""Load Black Friday 2026 products: electronics plus toys, home, kitchen and apparel.

Picks are common Black Friday buys and well-reviewed "best of" picks
(Wirecutter / Consumer Reports / RTINGS style). Same tuple format as load_products.py.
A product's grade comes from its parent company, so this command does not score anything;
it prints which new products have a graded parent and which parents still need scoring.
"""
from django.core.management.base import BaseCommand
from django.db.models import Count
from core.models import Company, Product

SOURCE = 'blackfriday_2026'

# Parent companies not yet in the DB (name, ticker, sector).
# Brands owned by companies already in the DB use the existing DB name in PRODUCTS below,
# e.g. "HP Inc.", "Whirlpool Corp.", "Nike, Inc." -- do not add those here.
NEW_COMPANIES = [
    ("Sony Group", "SONY", "Technology"),
    ("LG Electronics", "066570.KS", "Technology"),
    ("Lenovo Group", "0992.HK", "Technology"),           # also Motorola phones
    ("Bose", None, "Technology"),
    ("Sonos", "SONO", "Technology"),
    ("Nintendo", "7974.T", "Technology"),
    ("Valve Corporation", None, "Technology"),
    ("Panasonic", "6752.T", "Technology"),
    ("Canon", "7751.T", "Technology"),
    ("GoPro", "GPRO", "Technology"),
    ("Roku", "ROKU", "Technology"),
    ("TCL Electronics", "1070.HK", "Technology"),
    ("Hisense", None, "Technology"),
    ("Logitech", "LOGI", "Technology"),
    ("Anker Innovations", "300866.SZ", "Technology"),   # Anker, Soundcore, eufy
    ("Fairphone", None, "Technology"),
    ("Framework Computer", None, "Technology"),
    ("Oura", None, "Technology"),
    ("Philips", "PHG", "Technology"),
    ("Dyson", None, "Consumer Discretionary"),
    ("SharkNinja", "SN", "Consumer Discretionary"),      # Shark, Ninja
    ("Instant Brands", None, "Consumer Discretionary"),
    ("Breville Group", "BRG.AX", "Consumer Discretionary"),
    ("Vitamix", None, "Consumer Discretionary"),
    ("Le Creuset", None, "Consumer Discretionary"),
    ("Lodge Cast Iron", None, "Consumer Discretionary"),
    ("Therabody", None, "Consumer Discretionary"),
    ("YETI Holdings", "YETI", "Consumer Discretionary"),
    ("Pacific Market International", None, "Consumer Discretionary"),  # Stanley drinkware (not Stanley Black & Decker)
    ("Helen of Troy", "HELE", "Consumer Discretionary"),  # Hydro Flask
    ("LEGO Group", None, "Consumer Discretionary"),
    ("Mattel", "MAT", "Consumer Discretionary"),
    ("Spin Master", "TOY.TO", "Consumer Discretionary"),
    ("Patagonia", None, "Apparel"),
    ("Columbia Sportswear", "COLM", "Apparel"),
    ("Carhartt", None, "Apparel"),
    ("Allbirds", "BIRD", "Apparel"),
    ("Crocs", "CROX", "Apparel"),
]

# (product_name, brand_name, company_name, category, typical_price)
# company_name must match either an existing DB name or a NEW_COMPANIES name
PRODUCTS = [
    # === TVS ===
    ("LG C5 65-inch OLED TV", "LG", "LG Electronics", "tvs", 1999.99),
    ("Samsung S90F 65-inch OLED TV", "Samsung", "Samsung", "tvs", 1999.99),
    ("Samsung The Frame 55-inch TV", "Samsung", "Samsung", "tvs", 1299.99),
    ("Samsung Crystal UHD 55-inch 4K TV", "Samsung", "Samsung", "tvs", 379.99),
    ("Sony BRAVIA 8 II 65-inch OLED TV", "Sony", "Sony Group", "tvs", 2799.99),
    ("TCL QM7 65-inch QD-Mini LED TV", "TCL", "TCL Electronics", "tvs", 999.99),
    ("TCL 55-inch 4-Series 4K Google TV", "TCL", "TCL Electronics", "tvs", 299.99),
    ("Hisense U8 65-inch Mini-LED TV", "Hisense", "Hisense", "tvs", 1199.99),
    ("Vizio 50-inch 4K QLED TV", "Vizio", "Walmart", "tvs", 299.99),
    ("Roku Pro Series 65-inch QLED TV", "Roku", "Roku", "tvs", 899.99),
    ("Amazon Fire TV 55-inch Omni QLED", "Fire TV", "Amazon", "tvs", 549.99),

    # === STREAMING & AUDIO FOR TV ===
    ("Roku Streaming Stick 4K", "Roku", "Roku", "streaming", 49.99),
    ("Roku Ultra", "Roku", "Roku", "streaming", 99.99),
    ("Fire TV Stick 4K", "Fire TV", "Amazon", "streaming", 49.99),
    ("Google TV Streamer", "Google", "Alphabet (Google)", "streaming", 99.99),
    ("Apple TV 4K", "Apple TV", "Apple", "streaming", 129.00),
    ("onn. 4K Pro Streaming Device", "onn.", "Walmart", "streaming", 49.88),
    ("Sonos Arc Ultra Soundbar", "Sonos", "Sonos", "speakers", 999.00),
    ("Bose Smart Soundbar", "Bose", "Bose", "speakers", 499.00),

    # === LAPTOPS & COMPUTERS ===
    ("MacBook Air 13-inch (M4)", "MacBook", "Apple", "laptops", 999.00),
    ("MacBook Pro 14-inch", "MacBook", "Apple", "laptops", 1599.00),
    ("Dell 14 Plus Laptop", "Dell", "Dell", "laptops", 849.99),
    ("Alienware 16 Aurora Gaming Laptop", "Alienware", "Dell", "laptops", 1299.99),
    ("HP OmniBook 5 Laptop", "HP", "HP Inc.", "laptops", 699.99),
    ("HP Envy x360 2-in-1 Laptop", "HP", "HP Inc.", "laptops", 899.99),
    ("Lenovo IdeaPad Slim 3", "Lenovo", "Lenovo Group", "laptops", 549.99),
    ("Lenovo Yoga 7i 2-in-1", "Lenovo", "Lenovo Group", "laptops", 849.99),
    ("Lenovo ThinkPad X1 Carbon", "ThinkPad", "Lenovo Group", "laptops", 1799.00),
    ("Microsoft Surface Laptop 13.8-inch", "Surface", "Microsoft", "laptops", 999.99),
    ("Framework Laptop 13", "Framework", "Framework Computer", "laptops", 1049.00),
    ("Framework Laptop 12", "Framework", "Framework Computer", "laptops", 749.00),
    ("Mac mini", "Mac", "Apple", "computers", 599.00),

    # === COMPUTER ACCESSORIES ===
    ("Logitech MX Master 3S Mouse", "Logitech", "Logitech", "computer_accessories", 99.99),
    ("Logitech MX Keys S Keyboard", "Logitech", "Logitech", "computer_accessories", 109.99),
    ("Logitech G Pro X Superlight 2 Mouse", "Logitech G", "Logitech", "computer_accessories", 159.99),
    ("Dell 27 Plus 4K Monitor", "Dell", "Dell", "computer_accessories", 299.99),
    ("LG UltraGear 27-inch Gaming Monitor", "LG", "LG Electronics", "computer_accessories", 299.99),
    ("WD Elements 5TB Portable Hard Drive", "WD", "Western Digital", "computer_accessories", 139.99),
    ("Seagate Expansion 2TB Portable Hard Drive", "Seagate", "Seagate Technology", "computer_accessories", 79.99),
    ("HP OfficeJet Pro 9135e Printer", "HP", "HP Inc.", "computer_accessories", 299.99),
    ("Canon PIXMA Wireless Printer", "Canon", "Canon", "computer_accessories", 99.99),
    ("Anker Nano Power Bank", "Anker", "Anker Innovations", "computer_accessories", 49.99),

    # === PHONES ===
    ("iPhone 17", "iPhone", "Apple", "phones", 799.00),
    ("Samsung Galaxy S25", "Samsung Galaxy", "Samsung", "phones", 799.99),
    ("Google Pixel 10", "Pixel", "Alphabet (Google)", "phones", 799.00),
    ("Google Pixel 9a", "Pixel", "Alphabet (Google)", "phones", 499.00),
    ("Motorola Moto G (2025)", "Motorola", "Lenovo Group", "phones", 199.99),
    ("Fairphone (Gen. 6)", "Fairphone", "Fairphone", "phones", 599.00),

    # === TABLETS & E-READERS ===
    ("iPad (A16)", "iPad", "Apple", "tablets", 349.00),
    ("iPad Air 11-inch", "iPad", "Apple", "tablets", 599.00),
    ("Samsung Galaxy Tab S10 FE", "Samsung Galaxy", "Samsung", "tablets", 499.99),
    ("Amazon Fire HD 10 Tablet", "Fire", "Amazon", "tablets", 139.99),
    ("Kindle Paperwhite", "Kindle", "Amazon", "tablets", 159.99),
    ("Kindle Scribe", "Kindle", "Amazon", "tablets", 399.99),

    # === HEADPHONES ===
    ("AirPods Pro 3", "AirPods", "Apple", "headphones", 249.00),
    ("AirPods 4", "AirPods", "Apple", "headphones", 129.00),
    ("Beats Studio Pro", "Beats", "Apple", "headphones", 349.99),
    ("Sony WH-1000XM6 Headphones", "Sony", "Sony Group", "headphones", 449.99),
    ("Sony WF-1000XM5 Earbuds", "Sony", "Sony Group", "headphones", 299.99),
    ("Bose QuietComfort Ultra Headphones", "Bose", "Bose", "headphones", 449.00),
    ("Bose QuietComfort Earbuds", "Bose", "Bose", "headphones", 179.00),
    ("Samsung Galaxy Buds3 Pro", "Samsung Galaxy", "Samsung", "headphones", 249.99),
    ("Google Pixel Buds Pro 2", "Pixel", "Alphabet (Google)", "headphones", 229.00),
    ("Sonos Ace Headphones", "Sonos", "Sonos", "headphones", 449.00),
    ("Soundcore Space One Headphones", "Soundcore", "Anker Innovations", "headphones", 99.99),
    ("JBL Tune 520BT Headphones", "JBL", "Samsung", "headphones", 49.95),
    ("HyperX Cloud III Gaming Headset", "HyperX", "HP Inc.", "headphones", 99.99),
    ("Fairbuds Earbuds", "Fairphone", "Fairphone", "headphones", 149.00),

    # === SPEAKERS ===
    ("JBL Flip 7 Bluetooth Speaker", "JBL", "Samsung", "speakers", 149.95),
    ("JBL Charge 6 Bluetooth Speaker", "JBL", "Samsung", "speakers", 199.95),
    ("Bose SoundLink Flex", "Bose", "Bose", "speakers", 149.00),
    ("Sonos Era 100", "Sonos", "Sonos", "speakers", 199.00),
    ("Sonos Roam 2", "Sonos", "Sonos", "speakers", 179.00),

    # === GAMING ===
    ("Nintendo Switch 2", "Nintendo Switch", "Nintendo", "gaming", 449.99),
    ("Nintendo Switch 2 Mario Kart World Bundle", "Nintendo Switch", "Nintendo", "gaming", 499.99),
    ("Nintendo Switch OLED", "Nintendo Switch", "Nintendo", "gaming", 349.99),
    ("PlayStation 5 Console", "PlayStation", "Sony Group", "gaming", 499.99),
    ("PlayStation 5 Pro", "PlayStation", "Sony Group", "gaming", 749.99),
    ("PlayStation Portal", "PlayStation", "Sony Group", "gaming", 199.99),
    ("DualSense Wireless Controller", "PlayStation", "Sony Group", "gaming", 74.99),
    ("Xbox Series X", "Xbox", "Microsoft", "gaming", 599.99),
    ("Xbox Series S", "Xbox", "Microsoft", "gaming", 399.99),
    ("Xbox Wireless Controller", "Xbox", "Microsoft", "gaming", 64.99),
    ("Steam Deck OLED", "Steam Deck", "Valve Corporation", "gaming", 549.00),
    ("Lenovo Legion Go S", "Legion", "Lenovo Group", "gaming", 599.99),
    ("Meta Quest 3S", "Meta Quest", "Meta Platforms", "gaming", 299.99),

    # === SMART HOME ===
    ("Echo Dot (5th Gen)", "Echo", "Amazon", "smart_home", 49.99),
    ("Echo Show 8", "Echo", "Amazon", "smart_home", 149.99),
    ("Ring Battery Doorbell", "Ring", "Amazon", "smart_home", 99.99),
    ("Blink Outdoor 4 Camera", "Blink", "Amazon", "smart_home", 99.99),
    ("eero 6+ Mesh Wi-Fi", "eero", "Amazon", "smart_home", 139.99),
    ("Google Nest Thermostat", "Google Nest", "Alphabet (Google)", "smart_home", 129.99),
    ("Google Nest Doorbell", "Google Nest", "Alphabet (Google)", "smart_home", 179.99),
    ("Apple AirTag 4-Pack", "AirTag", "Apple", "smart_home", 99.00),
    ("eufy Security Video Doorbell", "eufy", "Anker Innovations", "smart_home", 99.99),
    ("Philips Hue White and Color Starter Kit", "Philips Hue", "Philips", "smart_home", 199.99),

    # === WEARABLES ===
    ("Apple Watch Series 11", "Apple Watch", "Apple", "wearables", 399.00),
    ("Apple Watch SE 3", "Apple Watch", "Apple", "wearables", 249.00),
    ("Samsung Galaxy Watch8", "Samsung Galaxy", "Samsung", "wearables", 349.99),
    ("Google Pixel Watch 4", "Pixel", "Alphabet (Google)", "wearables", 349.99),
    ("Fitbit Charge 6", "Fitbit", "Alphabet (Google)", "wearables", 159.95),
    ("Garmin Forerunner 265", "Garmin", "Garmin Ltd.", "wearables", 449.99),
    ("Garmin Venu 4", "Garmin", "Garmin Ltd.", "wearables", 549.99),
    ("Oura Ring 4", "Oura", "Oura", "wearables", 349.00),
    ("Ray-Ban Meta Smart Glasses", "Ray-Ban Meta", "Meta Platforms", "wearables", 299.00),

    # === CAMERAS ===
    ("Sony Alpha a7 IV Camera", "Sony", "Sony Group", "cameras", 2499.99),
    ("Sony ZV-E10 II Camera", "Sony", "Sony Group", "cameras", 999.99),
    ("Canon EOS R50 Camera", "Canon", "Canon", "cameras", 679.99),
    ("Panasonic Lumix S5 II Camera", "Lumix", "Panasonic", "cameras", 1999.99),
    ("GoPro HERO13 Black", "GoPro", "GoPro", "cameras", 399.99),

    # === KITCHEN APPLIANCES ===
    ("KitchenAid Artisan Stand Mixer", "KitchenAid", "Whirlpool Corp.", "kitchen", 449.99),
    ("Ninja CREAMi Ice Cream Maker", "Ninja", "SharkNinja", "kitchen", 199.99),
    ("Ninja Foodi DualZone Air Fryer", "Ninja", "SharkNinja", "kitchen", 179.99),
    ("Instant Pot Duo 6-Quart", "Instant Pot", "Instant Brands", "kitchen", 99.99),
    ("Instant Vortex Plus Air Fryer", "Instant", "Instant Brands", "kitchen", 129.99),
    ("Breville Barista Express Espresso Machine", "Breville", "Breville Group", "kitchen", 699.95),
    ("Breville Bambino Espresso Machine", "Breville", "Breville Group", "kitchen", 299.95),
    ("Keurig K-Mini Coffee Maker", "Keurig", "Keurig Dr Pepper", "kitchen", 99.99),
    ("Vitamix E310 Explorian Blender", "Vitamix", "Vitamix", "kitchen", 349.95),
    ("Crock-Pot 7-Quart Slow Cooker", "Crock-Pot", "Newell Brands", "kitchen", 59.99),
    ("Le Creuset Enameled Dutch Oven 5.5-Quart", "Le Creuset", "Le Creuset", "kitchen", 420.00),
    ("Lodge 12-inch Cast Iron Skillet", "Lodge", "Lodge Cast Iron", "kitchen", 34.99),
    ("Panasonic Countertop Microwave", "Panasonic", "Panasonic", "kitchen", 199.99),

    # === HOME APPLIANCES & TOOLS ===
    ("Dyson V15 Detect Cordless Vacuum", "Dyson", "Dyson", "home_appliances", 749.99),
    ("Shark Navigator Lift-Away Vacuum", "Shark", "SharkNinja", "home_appliances", 199.99),
    ("Shark Matrix Robot Vacuum", "Shark", "SharkNinja", "home_appliances", 449.99),
    ("eufy Robot Vacuum", "eufy", "Anker Innovations", "home_appliances", 299.99),
    ("DEWALT 20V MAX Drill and Driver Combo Kit", "DEWALT", "Stanley Black & Decker", "tools", 199.00),
    ("CRAFTSMAN Mechanics Tool Set", "CRAFTSMAN", "Stanley Black & Decker", "tools", 99.98),

    # === PERSONAL CARE & FITNESS ===
    ("Dyson Airwrap Multi-Styler", "Dyson", "Dyson", "personal_care", 599.99),
    ("Dyson Supersonic Hair Dryer", "Dyson", "Dyson", "personal_care", 429.99),
    ("Shark FlexStyle Air Styling System", "Shark", "SharkNinja", "personal_care", 299.99),
    ("Oral-B iO Series 5 Electric Toothbrush", "Oral-B", "Procter & Gamble", "personal_care", 129.99),
    ("Philips Sonicare 4100 Electric Toothbrush", "Philips Sonicare", "Philips", "personal_care", 49.96),
    ("Theragun Mini Massage Gun", "Theragun", "Therabody", "personal_care", 199.00),

    # === DRINKWARE & OUTDOOR ===
    ("Stanley Quencher H2.0 40oz Tumbler", "Stanley", "Pacific Market International", "drinkware", 45.00),
    ("YETI Rambler 20oz Tumbler", "YETI", "YETI Holdings", "drinkware", 38.00),
    ("YETI Tundra 45 Cooler", "YETI", "YETI Holdings", "outdoor", 325.00),
    ("Hydro Flask 32oz Wide Mouth Bottle", "Hydro Flask", "Helen of Troy", "drinkware", 44.95),
    ("Coleman 2-Burner Camp Stove", "Coleman", "Newell Brands", "outdoor", 69.99),

    # === TOYS ===
    ("LEGO Botanicals Flower Bouquet", "LEGO", "LEGO Group", "toys", 59.99),
    ("LEGO Classic Large Creative Brick Box", "LEGO", "LEGO Group", "toys", 59.99),
    ("LEGO Technic Set", "LEGO", "LEGO Group", "toys", 49.99),
    ("Barbie Dreamhouse", "Barbie", "Mattel", "toys", 199.99),
    ("Hot Wheels Track Set", "Hot Wheels", "Mattel", "toys", 49.99),
    ("UNO Card Game", "UNO", "Mattel", "toys", 9.99),
    ("Monopoly Board Game", "Monopoly", "Hasbro Inc.", "toys", 21.99),
    ("Play-Doh 10-Pack", "Play-Doh", "Hasbro Inc.", "toys", 9.99),
    ("Nerf Elite 2.0 Blaster", "Nerf", "Hasbro Inc.", "toys", 29.99),
    ("PAW Patrol Lookout Tower Playset", "PAW Patrol", "Spin Master", "toys", 69.99),
    ("Melissa & Doug Wooden Building Blocks", "Melissa & Doug", "Spin Master", "toys", 24.99),

    # === APPAREL ===
    ("Patagonia Better Sweater Fleece Jacket", "Patagonia", "Patagonia", "apparel", 149.00),
    ("Patagonia Nano Puff Jacket", "Patagonia", "Patagonia", "apparel", 239.00),
    ("The North Face 1996 Retro Nuptse Jacket", "The North Face", "VF Corporation", "apparel", 330.00),
    ("Columbia Steens Mountain Fleece", "Columbia", "Columbia Sportswear", "apparel", 60.00),
    ("Carhartt Knit Cuffed Beanie", "Carhartt", "Carhartt", "apparel", 21.99),
    ("Carhartt Loose Fit Washed Duck Jacket", "Carhartt", "Carhartt", "apparel", 139.99),
    ("Levi's 501 Original Jeans", "Levi's", "Levi Strauss", "apparel", 79.50),
    ("Lululemon Align High-Rise Pant", "Lululemon", "Lululemon Athletica", "apparel", 98.00),
    ("Lululemon ABC Pant", "Lululemon", "Lululemon Athletica", "apparel", 128.00),
    ("Under Armour Rival Fleece Hoodie", "Under Armour", "Under Armour (Class A)", "apparel", 55.00),
    ("Ralph Lauren Classic Fit Mesh Polo", "Polo Ralph Lauren", "Ralph Lauren Corporation", "apparel", 110.00),
    ("Coach Tabby Shoulder Bag", "Coach", "Tapestry, Inc.", "apparel", 450.00),

    # === FOOTWEAR ===
    ("Nike Air Force 1 '07", "Nike", "Nike, Inc.", "footwear", 115.00),
    ("Nike Pegasus 41 Running Shoe", "Nike", "Nike, Inc.", "footwear", 140.00),
    ("Adidas Samba OG", "Adidas", "Adidas", "footwear", 100.00),
    ("UGG Classic Mini Boot", "UGG", "Deckers Brands", "footwear", 160.00),
    ("UGG Tasman Slipper", "UGG", "Deckers Brands", "footwear", 110.00),
    ("HOKA Clifton 10 Running Shoe", "HOKA", "Deckers Brands", "footwear", 145.00),
    ("Vans Old Skool", "Vans", "VF Corporation", "footwear", 70.00),
    ("Allbirds Tree Runner", "Allbirds", "Allbirds", "footwear", 98.00),
    ("Crocs Classic Clog", "Crocs", "Crocs", "footwear", 49.99),
]


def _uri(name):
    return ("https://alonovo.cooperation.org/company/"
            + name.lower().replace(' ', '-').replace('.', '').replace('&', 'and'))


class Command(BaseCommand):
    help = 'Load Black Friday 2026 products (electronics, home, toys, apparel) with parent companies'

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

        loaded = skipped = 0
        errors = []
        for product_name, brand_name, company_name, category, price in PRODUCTS:
            company = company_map.get(company_name)
            if not company:
                errors.append(f"Company not found: '{company_name}' (for {product_name})")
                continue
            _, created = Product.objects.get_or_create(
                name=product_name,
                company=company,
                defaults={
                    'brand_name': brand_name,
                    'category': category,
                    'typical_price': price,
                    'source': SOURCE,
                },
            )
            if created:
                loaded += 1
            else:
                skipped += 1

        self.stdout.write(self.style.SUCCESS(
            f"\nDone: {loaded} products loaded, {skipped} already existed, "
            f"{companies_created} companies created"))
        if errors:
            self.stdout.write(self.style.WARNING(f"\n{len(errors)} errors:"))
            for e in errors:
                self.stdout.write(f"  {e}")

        # Coverage: a product only shows a grade if its parent company has value snapshots
        qs = Product.objects.filter(source=SOURCE).select_related('company').annotate(
            snaps=Count('company__value_snapshots'))
        self.stdout.write(f"\n{SOURCE} products by category:")
        for c in qs.values('category').annotate(n=Count('id', distinct=True)).order_by('-n'):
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
