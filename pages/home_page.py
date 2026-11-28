from pages.base_page import BasePage
from config.settings import UI_BASE_URL, TIMEOUT
from typing import Optional, Literal


class HomePage(BasePage):
    """Page object for the Sauce Demo inventory/home page."""

    URL = f"{UI_BASE_URL}/inventory.html"
    INVENTORY_ITEM = ".inventory_item"
    INVENTORY_ITEM_NAME = ".inventory_item_name"
    INVENTORY_ITEM_PRICE = ".inventory_item_price"
    ADD_TO_CART_BUTTON = "[data-test^='add-to-cart']"
    REMOVE_BUTTON = "[data-test^='remove']"
    SHOPPING_CART_BADGE = ".shopping_cart_badge"
    SHOPPING_CART_LINK = ".shopping_cart_link"
    SORT_DROPDOWN = "[data-test='product-sort-container']"
    BURGER_MENU = "#react-burger-menu-btn"
    BURGER_MENU_CONTAINER = ".bm-menu"
    BURGER_MENU_LINKS = "#nav-list a"
    PAGE_TITLE = ".title"
    FOOTER = "#footer"
    SOCIAL_LINKS = ".footer a"

    def navigate(
        self,
        path: str = "",
        wait_until: Literal[
            "load", "domcontentloaded", "networkidle", "commit"
        ] = "domcontentloaded",
        timeout: Optional[int] = None,
    ) -> None:
        super().navigate(self.URL, wait_until=wait_until, timeout=timeout)
        self.wait_until_ready()

    def wait_until_ready(self, timeout: int = TIMEOUT * 1000):
        """Wait for the inventory grid to finish rendering."""
        self.page.locator(self.INVENTORY_ITEM).first.wait_for(
            state="visible", timeout=timeout
        )

    def get_product_count(self) -> int:
        self.wait_until_ready()
        return self.page.locator(self.INVENTORY_ITEM).count()

    def get_product_names(self) -> list[str]:
        self.wait_until_ready()
        return self.page.locator(self.INVENTORY_ITEM_NAME).all_text_contents()

    def get_product_prices(self) -> list[str]:
        self.wait_until_ready()
        return self.page.locator(self.INVENTORY_ITEM_PRICE).all_text_contents()

    def add_item_to_cart(self, index: int = 0):
        self.wait_until_ready()
        self.page.locator(self.ADD_TO_CART_BUTTON).nth(index).click()

    def remove_item_from_cart(self, index: int = 0):
        self.wait_until_ready()
        self.page.locator(self.REMOVE_BUTTON).nth(index).click()

    def get_cart_badge_count(self) -> str:
        self.page.locator(self.SHOPPING_CART_BADGE).wait_for(
            state="visible", timeout=TIMEOUT * 1000
        )
        return self.get_text(self.SHOPPING_CART_BADGE)

    def is_cart_badge_visible(self) -> bool:
        return self.page.locator(self.SHOPPING_CART_BADGE).is_visible()

    def go_to_cart(self):
        self.page.locator(self.SHOPPING_CART_LINK).wait_for(
            state="visible", timeout=TIMEOUT * 1000
        )
        self.click(self.SHOPPING_CART_LINK)
        self.page.wait_for_url("**/cart.html", timeout=TIMEOUT * 1000)

    def sort_products(self, value: str):
        self.wait_until_ready()
        self.page.locator(self.SORT_DROPDOWN).select_option(value)

    def click_product(self, index: int = 0):
        """Open the product detail page for the item at index and wait for it."""
        self.wait_until_ready()
        self.page.locator(self.INVENTORY_ITEM_NAME).nth(index).click()
        self.page.wait_for_url("**/inventory-item.html*", timeout=TIMEOUT * 1000)

    def get_page_title(self) -> str:
        self.wait_until_ready()
        return self.get_text(self.PAGE_TITLE)

    def click_burger_menu(self):
        self.click(self.BURGER_MENU)

    def is_burger_menu_visible(self) -> bool:
        return self.page.locator(self.BURGER_MENU_CONTAINER).is_visible()

    def get_burger_menu_links(self) -> list[str]:
        return self.page.locator(self.BURGER_MENU_LINKS).all_text_contents()

    def click_burger_menu_link(self, link_text: str):
        self.page.get_by_role("link", name=link_text).click()

    def click_logout(self):
        self.click_burger_menu_link("Logout")

    def click_cart_icon(self):
        self.click(self.SHOPPING_CART_LINK)

    def is_footer_visible(self) -> bool:
        return self.page.locator(self.FOOTER).is_visible()

    def get_social_link_count(self) -> int:
        return self.page.locator(self.SOCIAL_LINKS).count()
