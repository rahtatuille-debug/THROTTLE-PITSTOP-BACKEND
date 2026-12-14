from django.db import migrations

IMG = "/static/catalog/products/"

# (category, name, price in KES, cover file or None, description)
PRODUCTS = [
    ("Accessories", "Santa Helmet Mask", 2500, "santa-helmet-mask",
     "A Santa hat and beard that fits over your full-face helmet."),
    ("Accessories", "Helmet Ponytail", 1500, "helmet-ponytail",
     "Braided ponytail for your helmet. KSh 1,500 each, or two for KSh 2,500. "
     "Colours: neon green, ice grey, purple pink, hot pink, blue neon pink and teal."),
    ("Boots", "Motowolf Riding Boots", 20000, "motowolf-riding-boots",
     "Motowolf riding boots. Size 42 in stock."),
    ("Electronics", "Fodsports FX-S Intercom", 8000, "fodsports-fx-s-intercom",
     "Bluetooth helmet intercom from Fodsports."),
    ("Bags", "Alpinestars Waist Bag", 8500, "alpinestars-waist-bags",
     "Alpinestars waist bags in several colours. Call to check which colours are in."),
    ("Helmet Care", "Helmet Spray", 1000, "helmet-spray",
     "Interior cleaner for your helmet."),
    ("Lighting", "Future Eyes F150 Pro", 20000, "future-eyes-f150-pro",
     "Future Eyes F150 Pro auxiliary lights. Shown fitted to a customer's bike."),
    ("Accessories", "Throttle Assist", 300, None, "Throttle assist for long rides."),
    ("Accessories", "Straps", 1200, None, "Straps for strapping down your luggage."),
    ("Accessories", "Pinlock Insert", 2000, None, "Pinlock insert to stop your visor fogging up."),
    ("Accessories", "Reflector Vest", 2000, None, "Reflector vest so you're seen on the road."),
]

BIKES = [
    ("Harley-Davidson LiveWire", 2800000, "harley-davidson-livewire",
     "Electric. No fuel, no clutch, just instant torque. Colour: orange. Call for year and mileage."),
    ("Kawasaki Ninja ZX-10R", 1500000, "kawasaki-ninja-zx-10r",
     "A litre-class superbike, built for the track. Year: 2015. Mileage: 43,000 km. Engine: 998cc. Colour: white."),
    ("BMW F 800 GS", 1100000, "bmw-f-800-gs",
     "Kitted out and ready for the long way round. Year: 2008. Mileage: 88,000 km. Engine: 798cc. "
     "Comes with a top box and lights."),
    ("Yamaha Ténéré 700", 1780000, "yamaha-tenere-700",
     "Built to go where the tarmac ends. Year: 2022. Mileage: 43,000 km. Engine: 689cc. Colour: blue."),
    ("Suzuki V-Strom 650XT", 1000000, "suzuki-v-strom-650xt",
     "Panniers, Future Eyes F150 lights, skid plate, handguards and a ProTaper fatbar. Exceptionally well kept. "
     "Year: 2017. Mileage: 67,200 km. Engine: 645cc. Colour: yellow. Price is ONO."),
    ("CFMOTO 300NK", 380000, "cfmoto-300nk",
     "Light, sharp and made for the city. Year: 2021. Mileage: 27,000 km. Engine: 292cc. Colour: black."),
]

ORBIT = "axor-catalogue-x-cross-dual-visor-orbit-helmet"


def add_products(apps, schema_editor):
    db = schema_editor.connection.alias
    Category = apps.get_model("catalog", "Category")
    Product = apps.get_model("catalog", "Product")
    rows = [(c, n, p, f, d) for c, n, p, f, d in PRODUCTS] + [("Motorcycles", n, p, f, d) for n, p, f, d in BIKES]
    for cat_name, name, price, cover, description in reversed(rows):
        slug = slugify(name)
        category, _ = Category.objects.using(db).get_or_create(slug=slugify(cat_name), defaults={"name": cat_name})
        # Stock stays blank: customers call to enquire until staff enter a stock count.
        Product.objects.using(db).get_or_create(slug=slug, defaults={
            "category": category, "name": name, "price": price, "description": description,
            "cover": IMG + cover + ".webp" if cover else "",
        })
    Product.objects.using(db).filter(slug=ORBIT, price__isnull=True).update(price=25000)


def remove_products(apps, schema_editor):
    Product = apps.get_model("catalog", "Product")
    names = [n for _, n, *_ in PRODUCTS] + [n for n, *_ in BIKES]
    Product.objects.using(schema_editor.connection.alias).filter(
        slug__in=[slugify(n) for n in names], helmet={}).delete()


def slugify(text):
    from django.utils.text import slugify as django_slugify
    return django_slugify(text)


class Migration(migrations.Migration):
    dependencies = [("catalog", "0002_shop_catalogue")]
    operations = [migrations.RunPython(add_products, remove_products)]
