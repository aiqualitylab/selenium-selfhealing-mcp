#!/usr/bin/env python3
"""
Selenium Self-Healing MCP Server
"""

import asyncio
import base64
import logging
import sys
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.common.exceptions import WebDriverException, TimeoutException
from mcp.server import Server
from mcp.types import Tool, TextContent, ImageContent
import mcp.server.stdio

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger(__name__)

app = Server("selenium-selfhealing")
browser = None


def start_browser():
    try:
        logger.info("Starting Chrome browser")
        options = webdriver.ChromeOptions()
        options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        driver = webdriver.Chrome(options=options)
        logger.info("Chrome browser started successfully")
        return driver
    except Exception as e:
        logger.error(f"Failed to start browser: {e}")
        raise


def get_browser():
    global browser
    if browser is None:
        browser = start_browser()
    return browser


def find_by_css(locator):
    try:
        element = get_browser().find_element(By.CSS_SELECTOR, locator)
        logger.debug(f"Found element with CSS: {locator}")
        return element
    except Exception as e:
        logger.debug(f"CSS locator failed: {locator} - {e}")
        return None


def find_by_text(text):
    try:
        if not text:
            return None
        
        text_lower = text.lower()
        search_words = text_lower.split()
        
        elements = get_browser().find_elements(By.XPATH, "//a | //button | //*[@role='button']")
        
        for elem in elements:
            try:
                if not elem.is_displayed():
                    continue
                    
                elem_text = elem.text.lower()
                
                if any(word in elem_text for word in search_words if len(word) > 2):
                    logger.info(f"Found element by text: {text}")
                    return elem
            except:
                continue
        
        all_elements = get_browser().find_elements(By.XPATH, "//*")
        for elem in all_elements:
            try:
                if not elem.is_displayed():
                    continue
                    
                elem_text = elem.text.lower()
                if text_lower in elem_text:
                    logger.info(f"Found element by text (fallback): {text}")
                    return elem
            except:
                continue
        
        logger.debug(f"No element found by text: {text}")
        return None
    except Exception as e:
        logger.error(f"Text search error: {e}")
        return None


def find_any_element():
    try:
        elements = get_browser().find_elements(By.XPATH, "//*[@id]")
        for elem in elements:
            try:
                if elem.is_displayed():
                    logger.info("Found visible element with ID")
                    return elem
            except:
                pass
        logger.debug("No visible elements with ID found")
        return None
    except Exception as e:
        logger.error(f"Element discovery error: {e}")
        return None


def get_locator(element):
    elem_id = element.get_attribute("id")
    if elem_id:
        return f"#{elem_id}"
    
    elem_name = element.get_attribute("name")
    if elem_name:
        return f"[name='{elem_name}']"
    
    return "element"


def heal(locator, description):
    logger.info(f"Healing attempt - Locator: {locator}, Description: {description}")
    
    element = find_by_css(locator)
    if element:
        logger.info("Original locator succeeded")
        return element, None
    
    element = find_by_text(description)
    if element:
        new_locator = get_locator(element)
        logger.info(f"Healed via text - New locator: {new_locator}")
        return element, new_locator
    
    element = find_any_element()
    if element:
        new_locator = get_locator(element)
        logger.info(f"Healed via visible element - New locator: {new_locator}")
        return element, new_locator
    
    logger.warning("All healing strategies failed")
    return None, None


@app.list_tools()
async def list_tools():
    return [
        Tool(
            name="open",
            description="Open a URL",
            inputSchema={
                "type": "object",
                "properties": {"url": {"type": "string"}},
                "required": ["url"]
            }
        ),
        Tool(
            name="click",
            description="Click element (with self-healing)",
            inputSchema={
                "type": "object",
                "properties": {
                    "locator": {"type": "string"},
                    "description": {"type": "string", "default": ""}
                },
                "required": ["locator"]
            }
        ),
        Tool(
            name="type",
            description="Type text (with self-healing)",
            inputSchema={
                "type": "object",
                "properties": {
                    "locator": {"type": "string"},
                    "text": {"type": "string"},
                    "description": {"type": "string", "default": ""}
                },
                "required": ["locator", "text"]
            }
        ),
        Tool(
            name="screenshot",
            description="Take a screenshot",
            inputSchema={"type": "object", "properties": {}}
        )
    ]


def do_open(args):
    try:
        url = args["url"]
        logger.info(f"Opening URL: {url}")
        b = get_browser()
        b.get(url)
        title = b.title
        logger.info(f"Opened successfully: {title}")
        return [TextContent(type="text", text=f"Opened: {title}")]
    except WebDriverException as e:
        logger.error(f"Navigation error: {e}")
        return [TextContent(type="text", text=f"Navigation failed: {str(e)}")]
    except Exception as e:
        logger.error(f"Unexpected error in open: {e}")
        return [TextContent(type="text", text=f"Error: {str(e)}")]


def do_click(args):
    try:
        element, new_locator = heal(args["locator"], args.get("description", ""))
        
        if not element:
            logger.warning(f"Click failed - Element not found: {args['locator']}")
            return [TextContent(type="text", text="Could not find element even with self-healing")]
        
        element.click()
        
        if new_locator:
            message = f"Clicked! NEW LOCATOR: {new_locator}"
            logger.info(f"Click successful with healing: {new_locator}")
        else:
            message = "Clicked!"
            logger.info("Click successful")
        
        return [TextContent(type="text", text=message)]
    except Exception as e:
        logger.error(f"Click error: {e}")
        return [TextContent(type="text", text=f"Click failed: {str(e)}")]


def do_type(args):
    try:
        element, new_locator = heal(args["locator"], args.get("description", ""))
        
        if not element:
            logger.warning(f"Type failed - Element not found: {args['locator']}")
            return [TextContent(type="text", text="Could not find element even with self-healing")]
        
        element.send_keys(args["text"])
        
        if new_locator:
            message = f"Typed! NEW LOCATOR: {new_locator}"
            logger.info(f"Type successful with healing: {new_locator}")
        else:
            message = "Typed!"
            logger.info("Type successful")
        
        return [TextContent(type="text", text=message)]
    except Exception as e:
        logger.error(f"Type error: {e}")
        return [TextContent(type="text", text=f"Type failed: {str(e)}")]


def do_screenshot(args):
    try:
        logger.info("Taking screenshot")
        b = get_browser()
        image = b.get_screenshot_as_png()
        image_base64 = base64.b64encode(image).decode()
        logger.info("Screenshot captured successfully")
        return [ImageContent(type="image", data=image_base64, mimeType="image/png")]
    except Exception as e:
        logger.error(f"Screenshot error: {e}")
        return [TextContent(type="text", text=f"Screenshot failed: {str(e)}")]


tools = {
    "open": do_open,
    "click": do_click,
    "type": do_type,
    "screenshot": do_screenshot
}


@app.call_tool()
async def call_tool(name, arguments):
    try:
        logger.info(f"Tool called: {name}")
        function = tools.get(name)
        if not function:
            logger.error(f"Unknown tool: {name}")
            return [TextContent(type="text", text=f"Unknown tool: {name}")]
        
        result = function(arguments)
        return result
    except Exception as e:
        logger.error(f"Tool execution error: {e}")
        return [TextContent(type="text", text=f"Tool error: {str(e)}")]


async def main():
    try:
        logger.info("Starting Selenium Self-Healing MCP Server")
        async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
            await app.run(read_stream, write_stream, app.create_initialization_options())
    except Exception as e:
        logger.critical(f"Server failed to start: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
