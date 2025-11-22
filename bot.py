import telebot
import json
import os
import re
from geopy.geocoders import Nominatim
from geopy.distance import geodesic
from telebot.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

print("🚛 Starting Smart Geo Truck Repair Bot...")

# ======== CONFIG ========
BOT_TOKEN = "8177924261:AAEtQ-OkpsleOePTuSkRSfy_nKoBs4iX5Tk"
ADMIN_PASSWORD = "P"
SEARCH_RADIUS_KM = 80  # 50 miles ≈ 80 km
# ========================

# Initialize bot and geocoder
bot = telebot.TeleBot(BOT_TOKEN)
geolocator = Nominatim(user_agent="truck_repair_bot")

# Shop data
shops = []

# Load shops
if os.path.exists("shops.json"):
    with open("shops.json", "r") as f:
        shops = json.load(f)
    print(f"✅ Loaded {len(shops)} shops")
else:
    shops = []
    print("✅ Created new shop database")


def save_shops():
    with open("shops.json", "w") as f:
        json.dump(shops, f, indent=2)


def get_coordinates(address):
    """Get latitude and longitude from address using geocoding"""
    try:
        location = geolocator.geocode(address)
        if location:
            return (location.latitude, location.longitude)
        return None
    except:
        return None


def find_nearby_shops(user_location, max_distance_km=80):
    """Find shops within specified distance using coordinates"""
    user_coords = get_coordinates(user_location)

    if not user_coords:
        return None  # Could not geocode the address

    nearby_shops = []

    for shop in shops:
        if 'latitude' in shop and 'longitude' in shop:
            shop_coords = (shop['latitude'], shop['longitude'])
            distance = geodesic(user_coords, shop_coords).kilometers

            if distance <= max_distance_km:
                shop_with_distance = shop.copy()
                shop_with_distance['distance_km'] = round(distance, 1)
                shop_with_distance['distance_miles'] = round(distance * 0.621371, 1)
                nearby_shops.append(shop_with_distance)

    # Sort by distance
    nearby_shops.sort(key=lambda x: x['distance_km'])
    return nearby_shops


def main_menu():
    markup = ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add(KeyboardButton('🔍 Search Nearby Shops'))
    markup.add(KeyboardButton('➕ Add New Shop'))
    markup.add(KeyboardButton('✏️ Edit/Delete Shops'))
    return markup


def admin_menu():
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton('📝 Edit Shop', callback_data='edit_shop'))
    markup.add(InlineKeyboardButton('🗑️ Delete Shop', callback_data='delete_shop'))
    markup.add(InlineKeyboardButton('📊 View All Shops', callback_data='view_all'))
    markup.add(InlineKeyboardButton('🔙 Main Menu', callback_data='main_menu'))
    return markup


# User sessions
user_sessions = {}


@bot.message_handler(commands=['start'])
def start(message):
    bot.send_message(
        message.chat.id,
        "🚛 *Truck Repair Shop Finder* 🚛\n\nI can find truck repair shops within 50 miles of your location!\n\n*Features:*\n• 🔍 Search shops by location\n• ➕ Add new shops (admin)\n• ✏️ Edit/Delete shops (admin)\n\nUse the buttons below:",
        reply_markup=main_menu(),
        parse_mode='Markdown'
    )


@bot.message_handler(func=lambda message: message.text == '🔍 Search Nearby Shops')
def search_shops(message):
    bot.send_message(
        message.chat.id,
        "📍 *Where is your truck located?*\n\nSend me:\n• Full address\n• City, State (e.g., Orlando, FL)\n• Zip code\n• Street address\n\nI'll find shops within 50 miles!",
        parse_mode='Markdown'
    )
    user_sessions[message.chat.id] = {'mode': 'searching_location'}


@bot.message_handler(func=lambda message: message.text == '➕ Add New Shop')
def add_shop(message):
    bot.send_message(message.chat.id, "🔒 Enter admin password to add a shop:")
    user_sessions[message.chat.id] = {'mode': 'awaiting_password'}


@bot.message_handler(func=lambda message: message.text == '✏️ Edit/Delete Shops')
def edit_shops(message):
    bot.send_message(message.chat.id, "🔒 Enter admin password to manage shops:")
    user_sessions[message.chat.id] = {'mode': 'awaiting_admin_password'}


@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    chat_id = call.message.chat.id

    if call.data == 'edit_shop':
        if not shops:
            bot.send_message(chat_id, "❌ No shops to edit!")
            return

        response = "📝 *Select a shop to edit:*\n\n"
        for i, shop in enumerate(shops, 1):
            response += f"*{i}. {shop['name']}*\n📍 {shop['address']}\n\n"

        response += "Send the shop number to edit (e.g., '1' for first shop)"
        bot.send_message(chat_id, response, parse_mode='Markdown')
        user_sessions[chat_id] = {'mode': 'editing_shop', 'step': 'select_shop'}

    elif call.data == 'delete_shop':
        if not shops:
            bot.send_message(chat_id, "❌ No shops to delete!")
            return

        response = "🗑️ *Select a shop to delete:*\n\n"
        for i, shop in enumerate(shops, 1):
            response += f"*{i}. {shop['name']}*\n📍 {shop['address']}\n\n"

        response += "Send the shop number to DELETE (e.g., '1' for first shop)\n\n⚠️ *This cannot be undone!*"
        bot.send_message(chat_id, response, parse_mode='Markdown')
        user_sessions[chat_id] = {'mode': 'deleting_shop', 'step': 'select_shop'}

    elif call.data == 'view_all':
        if not shops:
            bot.send_message(chat_id, "❌ No shops in database!")
            return

        response = "📊 *All Shops in Database:*\n\n"
        for i, shop in enumerate(shops, 1):
            response += f"*{i}. {shop['name']}*\n"
            response += f"📍 {shop['address']}\n"
            response += f"📞 {shop.get('phone', 'Not provided')}\n"
            response += f"⭐ Rating: {shop.get('rating', 'No rating')}/5\n\n"

        bot.send_message(chat_id, response, parse_mode='Markdown')

    elif call.data == 'main_menu':
        bot.send_message(chat_id, "🏠 Main Menu", reply_markup=main_menu())


@bot.message_handler(func=lambda message: True)
def handle_message(message):
    chat_id = message.chat.id
    text = message.text

    if chat_id in user_sessions:
        session = user_sessions[chat_id]

        # ADMIN PASSWORD CHECK
        if session['mode'] in ['awaiting_password', 'awaiting_admin_password']:
            if text == ADMIN_PASSWORD:
                if session['mode'] == 'awaiting_password':
                    session['mode'] = 'adding_shop'
                    session['step'] = 'name'
                    bot.send_message(chat_id, "✅ Password correct!\n\n📝 *Step 1/5:* Send shop name:",
                                     parse_mode='Markdown')
                else:
                    bot.send_message(chat_id, "✅ Admin access granted! What would you like to do?",
                                     reply_markup=admin_menu())
                    del user_sessions[chat_id]
            else:
                del user_sessions[chat_id]
                bot.send_message(chat_id, "❌ Wrong password!", reply_markup=main_menu())

        # SMART LOCATION SEARCH WITH GEOCODING
        elif session['mode'] == 'searching_location':
            bot.send_message(chat_id, "🔍 Searching for nearby shops...")

            nearby_shops = find_nearby_shops(text, SEARCH_RADIUS_KM)

            if nearby_shops is None:
                bot.send_message(
                    chat_id,
                    f"❌ Could not find location: *{text}*\n\nPlease try:\n• Different address format\n• City and state\n• Check spelling",
                    parse_mode='Markdown',
                    reply_markup=main_menu()
                )
            elif not nearby_shops:
                bot.send_message(
                    chat_id,
                    f"❌ No shops found within 50 miles of *{text}*\n\nTry:\n• Larger city nearby\n• Or add shops to that area first!",
                    parse_mode='Markdown',
                    reply_markup=main_menu()
                )
            else:
                response = f"✅ Found *{len(nearby_shops)}* shops within 50 miles of *{text}:*\n\n"
                for i, shop in enumerate(nearby_shops[:10], 1):  # Limit to 10 shops
                    response += f"*{i}. {shop['name']}*\n"
                    response += f"📍 {shop['address']}\n"
                    response += f"📞 {shop.get('phone', 'Not provided')}\n"
                    response += f"⭐ Rating: {shop.get('rating', 'No rating')}/5\n"
                    response += f"📏 {shop['distance_miles']} miles away\n\n"

                if len(nearby_shops) > 10:
                    response += f"*... and {len(nearby_shops) - 10} more shops*"

                bot.send_message(chat_id, response, parse_mode='Markdown', reply_markup=main_menu())

            del user_sessions[chat_id]

        # ADDING NEW SHOP WITH COORDINATES
        elif session['mode'] == 'adding_shop':
            if session['step'] == 'name':
                session['name'] = text
                session['step'] = 'address'
                bot.send_message(chat_id, "📍 *Step 2/5:* Send shop address (include city and state):",
                                 parse_mode='Markdown')

            elif session['step'] == 'address':
                session['address'] = text
                # Get coordinates for the address
                bot.send_message(chat_id, "🌐 Getting coordinates...")
                coords = get_coordinates(text)

                if coords:
                    session['latitude'] = coords[0]
                    session['longitude'] = coords[1]
                    session['step'] = 'phone'
                    bot.send_message(chat_id, "📞 *Step 3/5:* Send shop phone number:", parse_mode='Markdown')
                else:
                    bot.send_message(chat_id,
                                     "❌ Could not find coordinates for this address. Please check the address and try again.")

            elif session['step'] == 'phone':
                session['phone'] = text
                session['step'] = 'rating'
                bot.send_message(chat_id, "⭐ *Step 4/5:* Send shop rating (1.0 to 5.0):\n\nExamples: 4.5, 3.8, 5.0",
                                 parse_mode='Markdown')

            elif session['step'] == 'rating':
                try:
                    rating = float(text)
                    if 1.0 <= rating <= 5.0:
                        # Create the shop with coordinates
                        new_shop = {
                            'name': session['name'],
                            'address': session['address'],
                            'phone': session['phone'],
                            'rating': rating,
                            'latitude': session.get('latitude'),
                            'longitude': session.get('longitude')
                        }

                        shops.append(new_shop)
                        save_shops()

                        bot.send_message(
                            chat_id,
                            f"✅ *SHOP ADDED SUCCESSFULLY!* 🎉\n\n"
                            f"🏢 *Name:* {new_shop['name']}\n"
                            f"📍 *Address:* {new_shop['address']}\n"
                            f"📞 *Phone:* {new_shop['phone']}\n"
                            f"⭐ *Rating:* {new_shop['rating']}/5\n"
                            f"🌐 *Coordinates:* Saved\n\n"
                            f"📊 *Total shops:* {len(shops)}",
                            parse_mode='Markdown',
                            reply_markup=main_menu()
                        )
                        del user_sessions[chat_id]
                    else:
                        bot.send_message(chat_id, "❌ Rating must be between 1.0 and 5.0!")
                except ValueError:
                    bot.send_message(chat_id, "❌ Please send a valid number!")

        # EDITING SHOP (existing code)
        # ... [rest of your edit/delete code]

    else:
        bot.send_message(chat_id, "Please use the buttons below 👇", reply_markup=main_menu())


print("✅ Smart geo bot setup complete!")
print("🤖 Starting bot...")
bot.infinity_polling()