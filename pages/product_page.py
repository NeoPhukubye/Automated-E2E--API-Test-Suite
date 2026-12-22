from typing import Literal

from config.settings import TIMEOUT
from pages.base_page import BasePage


class ProductPage(BasePage):
    """Page object for the Sauce Demo product detail page."""

    # Selectors are scoped to the detail container. The inventory list uses the same
    # data-test values, and because Sauce Demo is a SPA the URL can change before the
    # list unmounts, so unscoped selectors briefly match all six inventory items.
    DETAIL_CONTAINER = ".inventory_details_container"
    PRODUCT_NAME = f"{DETAIL_CONTAINER} [data-test='inventory-item-name']"
    PRODUCT_DESCRIPTION = f"{DETAIL_CONTAINER} [data-test='inventory-item-desc']"
    PRODUCT_PRICE = f"{DETAIL_CONTAINER} [data-test='inventory-item-price']"
    ADD_TO_CART_BUTTON = f"{DETAIL_CONTAINER} [data-test^='add-to-cart']"
    REMOVE_BUTTON = f"{DETAIL_CONTAINER} [data-test^='remove']"
    BACK_BUTTON = "#back-to-products"
    PRODUCT_IMAGE = f"{DETAIL_CONTAINER} img.inventory_details_img"

    def wait_until_ready(self, timeout: int = TIMEOUT * 1000) -> None:
        """Wait for the product detail container to render."""
        self.page.locator(self.PRODUCT_NAME).wait_for(state="visible", timeout=timeout)

    def get_product_name(self) -> str:
        self.wait_until_ready()
        return self.get_text(self.PRODUCT_NAME)

    def get_product_description(self) -> str:
        self.wait_until_ready()
        return self.get_text(self.PRODUCT_DESCRIPTION)

    def get_product_price(self) -> str:
        self.wait_until_ready()
        return self.get_text(self.PRODUCT_PRICE)

    # Short aliases used by some tests
    get_price = get_product_price
    get_description = get_product_description

    def get_image_src(self) -> str | None:
        self.wait_until_ready()
        return self.page.locator(self.PRODUCT_IMAGE).get_attribute("src")

    def add_to_cart(self) -> None:
        self.wait_until_ready()
        self.click(self.ADD_TO_CART_BUTTON)

    def remove_from_cart(self) -> None:
        self.wait_until_ready()
        self.click(self.REMOVE_BUTTON)

    def go_back(
        self,
        wait_until: Literal["commit", "domcontentloaded", "load", "networkidle"] = "networkidle",
        timeout: int | None = None,
    ) -> None:
        """Return to the products list via the 'Back to products' link."""
        self.click(self.BACK_BUTTON)
        self.wait_for_url("**/inventory.html", wait_until=wait_until, timeout=timeout)
