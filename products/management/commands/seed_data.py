import io
from decimal import Decimal
from pathlib import Path

from django.contrib.auth.models import User
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from PIL import Image, ImageDraw, ImageFont

from accounts.models import Address
from orders.models import Order, OrderItem
from products.models import Category, Product, Review


def create_product_image(title: str, bg_color: tuple, accent_color: tuple) -> ContentFile:
    """Generate a clean, attractive placeholder product card image using Pillow."""
    width, height = 800, 600
    img = Image.new('RGB', (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    # Decorative geometric accent shapes
    draw.ellipse([520, -80, 900, 300], fill=accent_color)
    draw.ellipse([-90, 360, 260, 700], fill=accent_color)

    # Central card frame
    draw.rounded_rectangle([120, 110, 680, 490], radius=28, fill=(255, 255, 255))
    draw.rounded_rectangle([150, 140, 650, 360], radius=18, fill=bg_color)

    # Load default font safely
    font_large = ImageFont.load_default()
    font_small = ImageFont.load_default()

    # Center text inside card
    short_title = title[:26]
    draw.text((160, 390), short_title, fill=(15, 23, 42), font=font_large)
    draw.text((160, 425), 'ShopEase Curated Collection', fill=(37, 99, 235), font=font_small)

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return ContentFile(buf.getvalue(), name=f"{title.lower().replace(' ', '_')[:30]}.png")


class Command(BaseCommand):
    help = 'Seed ShopEase database with sample categories, products, reviews, and demo users.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--admin-password',
            default='Admin@12345',
            help='Password for demo admin account (username: admin)',
        )
        parser.add_argument(
            '--customer-password',
            default='Shopper@12345',
            help='Password for demo customer account (username: alex)',
        )

    def handle(self, *args, **options):
        self.stdout.write('Seeding ShopEase data...')

        # 1. Demo Users
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@shopease.local',
                'first_name': 'Store',
                'last_name': 'Admin',
                'is_staff': True,
                'is_superuser': True,
            },
        )
        if created:
            admin_user.set_password(options['admin_password'])
            admin_user.save()

        customer, cust_created = User.objects.get_or_create(
            username='alex',
            defaults={
                'email': 'alex@shopease.local',
                'first_name': 'Alex',
                'last_name': 'Morgan',
            },
        )
        if cust_created:
            customer.set_password(options['customer_password'])
            customer.save()
            customer.profile.phone = '+1-555-0142'
            customer.profile.save()
            Address.objects.get_or_create(
                user=customer,
                label='Home',
                defaults={
                    'full_name': 'Alex Morgan',
                    'phone': '+1-555-0142',
                    'street_address': '742 Evergreen Terrace',
                    'city': 'Austin',
                    'state': 'TX',
                    'postal_code': '78701',
                    'country': 'United States',
                    'is_default': True,
                },
            )

        # 2. Categories
        categories_data = [
            ('Electronics', 'fa-solid fa-laptop', 'Smartphones, headphones, laptops, and smart gadgets.'),
            ('Fashion', 'fa-solid fa-shirt', 'Everyday apparel, outerwear, and accessories.'),
            ('Home & Living', 'fa-solid fa-couch', 'Modern furniture, lighting, and cozy home upgrades.'),
            ('Sports & Fitness', 'fa-solid fa-dumbbell', 'Activewear, fitness trackers, and workout gear.'),
            ('Beauty & Care', 'fa-solid fa-sparkles', 'Skincare essentials, grooming kits, and wellness.'),
            ('Books & Office', 'fa-solid fa-book-open', 'Productivity tools, ergonomic gear, and reads.'),
        ]
        categories = {}
        for name, icon, desc in categories_data:
            cat, _ = Category.objects.get_or_create(
                name=name,
                defaults={'icon': icon, 'description': desc, 'is_active': True},
            )
            categories[name] = cat

        # 3. Products
        products_data = [
            {
                'category': 'Electronics',
                'name': 'AeroSound Wireless ANC Headphones',
                'sku': 'SE-EL-1001',
                'short_description': 'Active noise cancelling over-ear headphones with 40h battery life.',
                'description': 'Experience studio-grade clarity with hybrid active noise cancellation, plush memory-foam ear cushions, Bluetooth 5.3 multipoint connectivity, and fast USB-C charging.',
                'price': Decimal('199.99'),
                'discount_price': Decimal('149.99'),
                'stock': 28,
                'is_featured': True,
                'is_trending': True,
                'is_best_selling': True,
                'is_special_offer': True,
                'sales_count': 145,
                'colors': ((239, 246, 255), (191, 219, 254)),
            },
            {
                'category': 'Electronics',
                'name': 'PulseFit Pro Smart Watch',
                'sku': 'SE-EL-1002',
                'short_description': 'AMOLED fitness & health smartwatch with GPS and 10-day battery.',
                'description': 'Track heart rate, SpO2, sleep stages, and over 100 workout modes on a bright 1.43-inch AMOLED display with 5ATM water resistance.',
                'price': Decimal('249.00'),
                'discount_price': Decimal('189.00'),
                'stock': 19,
                'is_featured': True,
                'is_trending': True,
                'is_best_selling': False,
                'is_special_offer': True,
                'sales_count': 98,
                'colors': ((238, 242, 255), (199, 210, 254)),
            },
            {
                'category': 'Electronics',
                'name': 'UltraSlim 4K USB-C Monitor 27"',
                'sku': 'SE-EL-1003',
                'short_description': 'Crisp 4K IPS display with 65W USB-C power delivery.',
                'description': 'Designed for creators and professionals, this 27-inch UHD IPS monitor delivers 99% sRGB color accuracy and single-cable laptop charging.',
                'price': Decimal('379.00'),
                'discount_price': None,
                'stock': 12,
                'is_featured': True,
                'is_trending': False,
                'is_best_selling': True,
                'is_special_offer': False,
                'sales_count': 74,
                'colors': ((240, 249, 255), (186, 230, 253)),
            },
            {
                'category': 'Fashion',
                'name': 'Nordic Breeze Linen Jacket',
                'sku': 'SE-FA-2001',
                'short_description': 'Breathable tailored overshirt jacket for all-season layering.',
                'description': 'Crafted from sustainably sourced European linen-cotton blend with reinforced stitching, deep utility pockets, and a relaxed modern fit.',
                'price': Decimal('119.00'),
                'discount_price': Decimal('89.00'),
                'stock': 35,
                'is_featured': True,
                'is_trending': True,
                'is_best_selling': False,
                'is_special_offer': True,
                'sales_count': 86,
                'colors': ((248, 250, 252), (203, 213, 225)),
            },
            {
                'category': 'Fashion',
                'name': 'UrbanStride Minimalist Sneakers',
                'sku': 'SE-FA-2002',
                'short_description': 'Lightweight vegan leather sneakers with cloud-cushion insole.',
                'description': 'Built for all-day city walking with breathable mesh lining, shock-absorbing EVA midsole, and timeless clean white-and-blue accents.',
                'price': Decimal('95.00'),
                'discount_price': None,
                'stock': 42,
                'is_featured': False,
                'is_trending': True,
                'is_best_selling': True,
                'is_special_offer': False,
                'sales_count': 132,
                'colors': ((239, 246, 255), (147, 197, 253)),
            },
            {
                'category': 'Home & Living',
                'name': 'Lumina Smart LED Desk Lamp',
                'sku': 'SE-HL-3001',
                'short_description': 'Stepless dimming lamp with wireless Qi phone charging pad.',
                'description': 'Eye-care flicker-free LED lighting with 5 color temperatures, touch slider brightness control, and built-in 15W fast wireless charger.',
                'price': Decimal('69.99'),
                'discount_price': Decimal('49.99'),
                'stock': 4,
                'is_featured': True,
                'is_trending': False,
                'is_best_selling': True,
                'is_special_offer': True,
                'sales_count': 118,
                'colors': ((254, 249, 195), (253, 224, 71)),
            },
            {
                'category': 'Home & Living',
                'name': 'BrewMaster Precision Pour-Over Kettle',
                'sku': 'SE-HL-3002',
                'short_description': 'Variable temperature gooseneck electric kettle in matte finish.',
                'description': '1200W quick-heat stainless steel kettle with precise 1-degree temperature control and 60-minute hold mode for coffee and tea enthusiasts.',
                'price': Decimal('84.00'),
                'discount_price': None,
                'stock': 22,
                'is_featured': False,
                'is_trending': True,
                'is_best_selling': False,
                'is_special_offer': False,
                'sales_count': 54,
                'colors': ((241, 245, 249), (148, 163, 184)),
            },
            {
                'category': 'Sports & Fitness',
                'name': 'FlexCore Non-Slip Yoga Mat',
                'sku': 'SE-SF-4001',
                'short_description': '6mm eco-friendly TPE mat with alignment lines & carry strap.',
                'description': 'Dual-layer textured surface offers superior grip during intense flows, protecting joints without harmful phthalates or PVC.',
                'price': Decimal('48.00'),
                'discount_price': Decimal('36.00'),
                'stock': 50,
                'is_featured': False,
                'is_trending': False,
                'is_best_selling': True,
                'is_special_offer': True,
                'sales_count': 160,
                'colors': ((236, 253, 245), (167, 243, 208)),
            },
            {
                'category': 'Sports & Fitness',
                'name': 'HydroPeak Insulated Bottle 1L',
                'sku': 'SE-SF-4002',
                'short_description': 'Double-wall vacuum flask keeps drinks cold 24h / hot 12h.',
                'description': '18/8 food-grade stainless steel with leak-proof chug cap and powder-coated sweat-free grip.',
                'price': Decimal('32.00'),
                'discount_price': None,
                'stock': 65,
                'is_featured': False,
                'is_trending': True,
                'is_best_selling': True,
                'is_special_offer': False,
                'sales_count': 210,
                'colors': ((224, 242, 254), (125, 211, 252)),
            },
            {
                'category': 'Beauty & Care',
                'name': 'PureGlow Vitamin C Serum Kit',
                'sku': 'SE-BC-5001',
                'short_description': '20% Vitamin C + Hyaluronic Acid brightening daily skincare duo.',
                'description': 'Dermatologist-tested vegan formula boosts radiance, evens skin tone, and locks in hydration without harsh fragrances.',
                'price': Decimal('54.00'),
                'discount_price': Decimal('42.00'),
                'stock': 30,
                'is_featured': True,
                'is_trending': True,
                'is_best_selling': False,
                'is_special_offer': True,
                'sales_count': 79,
                'colors': ((255, 247, 237), (254, 215, 170)),
            },
            {
                'category': 'Books & Office',
                'name': 'ErgoType Mechanical Wireless Keyboard',
                'sku': 'SE-BO-6001',
                'short_description': 'Compact 75% hot-swappable mechanical keyboard for Mac & Windows.',
                'description': 'Tactile quiet brown switches, aluminum frame, Bluetooth 5.1 multi-device pairing, and long-lasting rechargeable battery.',
                'price': Decimal('129.00'),
                'discount_price': Decimal('109.00'),
                'stock': 16,
                'is_featured': True,
                'is_trending': True,
                'is_best_selling': True,
                'is_special_offer': False,
                'sales_count': 104,
                'colors': ((239, 246, 255), (96, 165, 250)),
            },
            {
                'category': 'Books & Office',
                'name': 'Deep Work & Systems Hardcover Set',
                'sku': 'SE-BO-6002',
                'short_description': 'Curated 2-book productivity bundle with minimalist notebook.',
                'description': 'A thoughtful desk set combining modern focus principles with a lay-flat dotted journal for daily planning.',
                'price': Decimal('45.00'),
                'discount_price': None,
                'stock': 25,
                'is_featured': False,
                'is_trending': False,
                'is_best_selling': False,
                'is_special_offer': False,
                'sales_count': 41,
                'colors': ((248, 250, 252), (191, 219, 254)),
            },
            {
                'category': 'Electronics',
                'name': 'ProBook 14 Laptop',
                'sku': 'SE-EL-1004',
                'short_description': 'Powerful everyday laptop.',
                'description': 'Reliable 14-inch laptop for work, study, and entertainment.',
                'price': Decimal('1299.00'),
                'discount_price': None,
                'stock': 18,
                'is_featured': True,
                'is_trending': True,
                'is_best_selling': False,
                'is_special_offer': False,
                'sales_count': 66,
                'colors': ((241, 245, 249), (148, 163, 184)),
                'image_filename': 'laptop.png',
            },
            {
                'category': 'Electronics',
                'name': 'Nova 5G Smartphone',
                'sku': 'SE-EL-1005',
                'short_description': 'Fast 5G smartphone.',
                'description': 'A sleek 5G smartphone with an immersive display and advanced camera.',
                'price': Decimal('699.00'),
                'discount_price': None,
                'stock': 24,
                'is_featured': True,
                'is_trending': True,
                'is_best_selling': False,
                'is_special_offer': False,
                'sales_count': 91,
                'colors': ((239, 246, 255), (147, 197, 253)),
                'image_filename': 'smartphone.png',
            },
            {
                'category': 'Electronics',
                'name': 'SoundGo Bluetooth Speaker',
                'sku': 'SE-EL-1006',
                'short_description': 'Portable Bluetooth speaker.',
                'description': 'Compact wireless speaker with rich sound and all-day battery life.',
                'price': Decimal('79.99'),
                'discount_price': None,
                'stock': 32,
                'is_featured': True,
                'is_trending': True,
                'is_best_selling': False,
                'is_special_offer': False,
                'sales_count': 57,
                'colors': ((240, 253, 250), (94, 234, 212)),
                'image_filename': 'bluetooth-speaker.png',
            },
            {
                'category': 'Fashion',
                'name': 'Essential Cotton T-Shirt',
                'sku': 'SE-FA-2003',
                'short_description': 'Soft everyday cotton tee.',
                'description': 'Comfortable premium cotton T-shirt for everyday wear.',
                'price': Decimal('29.00'),
                'discount_price': None,
                'stock': 60,
                'is_featured': True,
                'is_trending': True,
                'is_best_selling': False,
                'is_special_offer': False,
                'sales_count': 73,
                'colors': ((248, 250, 252), (203, 213, 225)),
                'image_filename': 'classic-tshirt.png',
            },
            {
                'category': 'Fashion',
                'name': 'Metro Everyday Backpack',
                'sku': 'SE-FA-2004',
                'short_description': 'Versatile everyday backpack.',
                'description': 'Durable commuter backpack with organized laptop storage.',
                'price': Decimal('65.00'),
                'discount_price': None,
                'stock': 28,
                'is_featured': True,
                'is_trending': True,
                'is_best_selling': False,
                'is_special_offer': False,
                'sales_count': 48,
                'colors': ((239, 246, 255), (147, 197, 253)),
                'image_filename': 'backpack.png',
            },
            {
                'category': 'Fashion',
                'name': 'Classic Steel Fashion Watch',
                'sku': 'SE-FA-2005',
                'short_description': 'Classic minimalist watch.',
                'description': 'Refined stainless-steel watch with a clean minimalist dial.',
                'price': Decimal('89.00'),
                'discount_price': None,
                'stock': 20,
                'is_featured': True,
                'is_trending': True,
                'is_best_selling': False,
                'is_special_offer': False,
                'sales_count': 52,
                'colors': ((248, 250, 252), (203, 213, 225)),
                'image_filename': 'fashion-watch.png',
            },
        ]

        seeded_product_images = {
            'AeroSound Wireless ANC Headphones': 'aerosound_wireless_anc_headpho.png',
            'PulseFit Pro Smart Watch': 'pulsefit_pro_smart_watch.png',
            'UltraSlim 4K USB-C Monitor 27"': 'ultraslim_4k_usb-c_monitor_27.png',
            'Nordic Breeze Linen Jacket': 'nordic_breeze_linen_jacket.png',
            'UrbanStride Minimalist Sneakers': 'urbanstride_minimalist_sneaker.png',
            'Lumina Smart LED Desk Lamp': 'lumina_smart_led_desk_lamp.png',
            'BrewMaster Precision Pour-Over Kettle': 'brewmaster_precision_pour-over.png',
            'FlexCore Non-Slip Yoga Mat': 'flexcore_non-slip_yoga_mat.png',
            'HydroPeak Insulated Bottle 1L': 'hydropeak_insulated_bottle_1l.png',
            'PureGlow Vitamin C Serum Kit': 'pureglow_vitamin_c_serum_kit.png',
            'ErgoType Mechanical Wireless Keyboard': 'ergotype_mechanical_wireless_k.png',
            'Deep Work & Systems Hardcover Set': 'deep_work__systems_hardcover_.png',
        }
        created_products = []
        for item in products_data:
            cat = categories[item['category']]
            product, p_created = Product.objects.get_or_create(
                sku=item['sku'],
                defaults={
                    'category': cat,
                    'name': item['name'],
                    'short_description': item['short_description'],
                    'description': item['description'],
                    'price': item['price'],
                    'discount_price': item['discount_price'],
                    'stock': item['stock'],
                    'is_featured': item['is_featured'],
                    'is_trending': item['is_trending'],
                    'is_best_selling': item['is_best_selling'],
                    'is_special_offer': item['is_special_offer'],
                    'sales_count': item['sales_count'],
                    'is_active': True,
                },
            )
            if p_created or not product.image:
                image_filename = item.get('image_filename') or seeded_product_images.get(item['name'])
                media_image = Path(settings.MEDIA_ROOT) / 'products' / image_filename if image_filename else None
                if media_image and media_image.exists():
                    product.image = f'products/{image_filename}'
                    product.save(update_fields=['image'])
                else:
                    img_file = create_product_image(item['name'], item['colors'][0], item['colors'][1])
                    product.image.save(img_file.name, img_file, save=True)
            created_products.append(product)

        # Use a representative product image for categories that do not have one yet.
        category_representatives = {
            'Electronics': 'AeroSound Wireless ANC Headphones',
            'Fashion': 'Nordic Breeze Linen Jacket',
            'Home & Living': 'Lumina Smart LED Desk Lamp',
            'Sports & Fitness': 'FlexCore Non-Slip Yoga Mat',
            'Beauty & Care': 'PureGlow Vitamin C Serum Kit',
            'Books & Office': 'Deep Work & Systems Hardcover Set',
        }
        for category_name, product_name in category_representatives.items():
            category = categories.get(category_name)
            representative = next((p for p in created_products if p.name == product_name), None)
            if category and representative and not category.image:
                category.image = representative.image.name
                category.save(update_fields=['image'])

        # 4. Sample Reviews
        if created_products:
            Review.objects.get_or_create(
                product=created_products[0],
                user=customer,
                defaults={
                    'rating': 5,
                    'title': 'Incredible sound and comfort',
                    'comment': 'Battery lasts all week on my commute and the noise cancellation blocks out train noise effortlessly.',
                },
            )
            Review.objects.get_or_create(
                product=created_products[4],
                user=customer,
                defaults={
                    'rating': 4,
                    'title': 'Super light everyday shoes',
                    'comment': 'Very comfortable right out of the box and pairs easily with jeans or chinos.',
                },
            )

        # 5. Sample initial Order (so admin dashboard starts with real non-zero history)
        if not Order.objects.exists() and len(created_products) >= 2:
            p1, p2 = created_products[0], created_products[5]
            subtotal = p1.effective_price + p2.effective_price
            order = Order.objects.create(
                user=customer,
                full_name='Alex Morgan',
                email='alex@shopease.local',
                phone='+1-555-0142',
                street_address='742 Evergreen Terrace',
                city='Austin',
                state='TX',
                postal_code='78701',
                country='United States',
                payment_method=Order.PAYMENT_TEST_ONLINE,
                payment_status=Order.PAYMENT_STATUS_PAID,
                transaction_ref='TEST-TXN-SEED01',
                status=Order.STATUS_DELIVERED,
                subtotal=subtotal,
                shipping_charge=Decimal('0.00'),
                total_amount=subtotal,
            )
            OrderItem.objects.create(
                order=order,
                product=p1,
                product_name=p1.name,
                product_sku=p1.sku,
                unit_price=p1.effective_price,
                quantity=1,
            )
            OrderItem.objects.create(
                order=order,
                product=p2,
                product_name=p2.name,
                product_sku=p2.sku,
                unit_price=p2.effective_price,
                quantity=1,
            )

        self.stdout.write(self.style.SUCCESS('ShopEase database seeded successfully!'))
