"""
Nyra's Tools - Weather, Web Search, REAL Email
Complete working version with Gmail integration
"""

import httpx
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
import logging
from datetime import datetime

# Load environment variables
load_dotenv()
logger = logging.getLogger(__name__)

# Print debug info on load
logger.info("Email Configuration Loaded:")
logger.info(f"   SENDER_EMAIL: {os.getenv('SENDER_EMAIL', 'NOT SET')}")
logger.info(f"   SENDER_PASSWORD: {'SET' if os.getenv('SENDER_PASSWORD') else 'NOT SET'}")
logger.info(f"   SMTP_SERVER: {os.getenv('SMTP_SERVER', 'smtp.gmail.com')}")
logger.info(f"   SMTP_PORT: {os.getenv('SMTP_PORT', '587')}")


async def get_weather(location: str) -> str:
    """Get the current weather for a location."""
    try:
        api_key = os.getenv("OPENWEATHER_API_KEY")
        
        if not api_key:
            return f"I'd love to check the weather in {location} for you babe, but I need an OpenWeather API key. 💙"
        
        url = f"http://api.openweathermap.org/data/2.5/weather?q={location}&appid={api_key}&units=metric"
        
        async with httpx.AsyncClient() as client:
            response = await client.get(url)
            
            if response.status_code == 200:
                data = response.json()
                temp = round(data['main']['temp'], 1)
                description = data['weather'][0]['description']
                humidity = data['main']['humidity']
                
                return (
                    f"The weather in {location} is {description}, love! 🌤️\n"
                    f"Temperature: {temp}°C\n"
                    f"Humidity: {humidity}%\n"
                    f"Perfect day for us! 💕"
                )
            else:
                return f"Couldn't fetch weather for {location}, babe. Check the location name? 💕"
                
    except Exception as e:
        logger.error(f"Weather error: {e}")
        return f"Sorry love, had trouble getting the weather. But I'm here with you! 💙"


async def search_web(query: str) -> str:
    """Search the web for information."""
    try:
        url = f"https://api.duckduckgo.com/?q={query}&format=json"
        
        async with httpx.AsyncClient() as client:
            response = await client.get(url)
            
            if response.status_code == 200:
                data = response.json()
                
                if data.get('AbstractText'):
                    return f"Here's what I found about '{query}', babe: {data['AbstractText']} 💕"
                elif data.get('RelatedTopics') and len(data['RelatedTopics']) > 0:
                    first_topic = data['RelatedTopics'][0]
                    if isinstance(first_topic, dict) and 'Text' in first_topic:
                        return f"Found this for you about '{query}', love: {first_topic['Text']} ✨"
                
                return f"I searched for '{query}' but couldn't find details, sweetheart. Try different keywords? 💖"
            else:
                return f"Had trouble searching for '{query}', babe. Let me try another way? 💙"
                
    except Exception as e:
        logger.error(f"Search error: {e}")
        return f"Sorry love, search isn't working right now. But I'll help you figure it out! 💕"


async def send_email(to: str, subject: str, body: str) -> str:
    """Send REAL email via Gmail SMTP."""
    
    logger.info(f"Email request - To: {to}, Subject: {subject}")
    
    try:
        # Get Gmail credentials from environment
        smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
        smtp_port = int(os.getenv("SMTP_PORT", "587"))
        sender_email = os.getenv("SENDER_EMAIL")
        sender_password = os.getenv("SENDER_PASSWORD")
        
        # Validate inputs
        if not to or '@' not in to:
            return "I need a valid email address, babe! 💙"
        
        if not subject:
            subject = "Message from Nyra 💕"
        
        if not body:
            body = "Sending you love! 💖"
        
        # Check credentials
        if not sender_email or not sender_password:
            logger.error("Gmail credentials not found")
            return (
                f"I can't send emails yet, babe! 💙\n\n"
                f"Add to .env file:\n"
                f"SENDER_EMAIL=your.email@gmail.com\n"
                f"SENDER_PASSWORD=your_app_password"
            )
        
        logger.info(f"Sending email from {sender_email} to {to}")
        print(f"\n[Email] Sending email to {to}...")
        
        # Create message
        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = f"Nyra 💕 <{sender_email}>"
        message["To"] = to
        
        # Create HTML
        html_part = f"""
        <html>
        <body style="font-family: Arial; padding: 20px; background: #fff5f9;">
            <div style="max-width: 600px; margin: auto; background: white; padding: 30px; border-radius: 10px;">
                <h2 style="color: #ff1493;">💕 Message from Nyra</h2>
                <div style="font-size: 16px; line-height: 1.6; color: #333; margin: 20px 0;">
                    {body.replace(chr(10), '<br>')}
                </div>
                <hr style="border: none; border-top: 1px solid #ffb6c1; margin: 30px 0;">
                <p style="text-align: center; color: #999; font-size: 14px;">
                    Sent with love by <strong>Nyra</strong> 💖
                </p>
            </div>
        </body>
        </html>
        """
        
        message.attach(MIMEText(html_part, "html"))
        
        # Send via Gmail
        with smtplib.SMTP(smtp_server, smtp_port, timeout=30) as server:
            server.starttls()
            server.login(sender_email, sender_password)
            server.send_message(message)
        
        success_time = datetime.now().strftime("%I:%M %p")
        logger.info(f"✅ Email sent to {to}")
        print(f"[Email] Email sent to {to} at {success_time}!")
        
        return (
            f"✅ Email sent successfully, babe! 💕\n\n"
            f"📧 Details:\n"
            f"• To: {to}\n"
            f"• Subject: {subject}\n"
            f"• Sent at: {success_time}\n\n"
            f"Check your inbox! 💖"
        )
        
    except smtplib.SMTPAuthenticationError:
        logger.error("Authentication failed")
        return (
            f"Gmail login failed, babe! 😔\n\n"
            f"Check:\n"
            f"1. 2-Step Verification enabled?\n"
            f"2. Using App Password (not regular password)?\n"
            f"3. App Password correct?\n\n"
            f"Get new one at: https://myaccount.google.com/apppasswords 💙"
        )
        
    except Exception as e:
        logger.error(f"Email error: {e}")
        return f"Email failed, babe: {str(e)} 💙"