(function () {
    "use strict";

    var MESSAGES = {
        selectAttributes: "Please select all required attributes to see the price and availability.",
        checking: "Checking availability...",
        unavailable: "This combination is not available. Please try another selection.",
        outOfStock: "This variant is out of stock.",
        noVariants: "This product is currently unavailable.",
        requestError: "Unable to load the selected variant. Please try again."
    };

    function onReady(callback) {
        if (document.readyState === "loading") {
            document.addEventListener("DOMContentLoaded", callback);
        } else {
            callback();
        }
    }

    onReady(function () {
        var selector = document.getElementById("variant-selector");
        var purchase = document.getElementById("product-purchase");

        if (!selector || !purchase) {
            return;
        }

        var priceElement = document.getElementById("product-price");
        var stockElement = document.getElementById("product-stock");
        var messageElement = document.getElementById("product-message");
        var quantityGroup = document.getElementById("product-quantity-group");
        var quantityInput = document.getElementById("product-quantity");
        var minusButton = document.getElementById("quantity-minus");
        var plusButton = document.getElementById("quantity-plus");
        var addToCartButton = document.getElementById("add-to-cart-btn");
        var variantsData = document.getElementById("product-variants-data");
        var cartQtyData = document.getElementById("cart-variant-qty");
        var cartVariantInput = document.getElementById("cart-variant-id");

        if (!priceElement || !stockElement || !messageElement || !quantityGroup ||
            !quantityInput || !minusButton || !plusButton || !addToCartButton) {
            return;
        }

        function readCartQty() {
            var cart = {};
            if (!cartQtyData) {
                return cart;
            }

            cartQtyData.querySelectorAll("[data-variant-id]").forEach(function (node) {
                var qty = parseInt(node.dataset.qty, 10);
                cart[String(node.dataset.variantId)] = Number.isFinite(qty) && qty > 0 ? qty : 0;
            });

            return cart;
        }

        var cartQty = readCartQty();

        var endpoint = selector.dataset.url;
        var hasAttributes = selector.dataset.hasAttributes === "true";
        var optionInputs = Array.prototype.slice.call(
            selector.querySelectorAll(".variant-option")
        );
        var attributeNames = new Set(optionInputs.map(function (input) {
            return input.name;
        }));

        var state = {
            variantId: null,
            price: null,
            compareAtPrice: null,
            stock: 0,
            quantity: 1
        };

        var requestSequence = 0;
        var activeController = null;
        var supportsAbortController = typeof window.AbortController !== "undefined";

        function setMessage(text, toneClass) {
            messageElement.textContent = text || "";
            messageElement.classList.remove("text-muted", "text-danger", "text-success");

            if (toneClass) {
                messageElement.classList.add(toneClass);
            }
        }

        function hasPrice(value) {
            return value !== null && typeof value !== "undefined" && value !== "";
        }

        function setPrice(price, compareAtPrice) {
            var priceHeading = document.createElement("h3");
            priceHeading.className = "font-weight-semi-bold mb-0";

            priceElement.textContent = "";

            if (!hasPrice(price)) {
                priceHeading.textContent = "\u2014";
                priceElement.appendChild(priceHeading);
                return;
            }

            priceHeading.textContent = "$" + price;
            priceElement.appendChild(priceHeading);

            if (!hasPrice(compareAtPrice)) {
                return;
            }

            var compareWrapper = document.createElement("h6");
            compareWrapper.className = "text-muted ml-2 mb-0";

            var comparePrice = document.createElement("del");
            comparePrice.textContent = "$" + compareAtPrice;

            compareWrapper.appendChild(comparePrice);
            priceElement.appendChild(compareWrapper);
        }

        function setStockDisplay() {
            stockElement.classList.remove("text-danger");

            if (state.variantId === null) {
                stockElement.textContent = "";
                return;
            }

            if (state.stock > 0) {
                stockElement.textContent = "Stock: " + state.stock;
            } else {
                stockElement.textContent = "Out of stock";
                stockElement.classList.add("text-danger");
            }
        }

        function updateQuantityControls() {
            var purchasable = state.variantId !== null && state.stock > 0;
            var inCartQty = state.variantId ? (cartQty[state.variantId] || 0) : 0;
            var inCart = inCartQty > 0;

            // Keep cart context in sync for the form submit.
            if (cartVariantInput) {
                cartVariantInput.value = state.variantId || "";
                cartVariantInput.disabled = !state.variantId;
            }
            if (inCart) {
                state.quantity = inCartQty;
                quantityInput.value = String(inCartQty);
            }

            // Show add-to-cart only when the selected variant is not in the cart.
            addToCartButton.classList.toggle("d-none", inCart);
            addToCartButton.disabled = !purchasable || inCart;

            // Show quantity controls only for a variant already in the cart.
            quantityGroup.classList.toggle("d-none", !inCart);
            quantityGroup.classList.toggle("is-disabled", !inCart);
            quantityInput.disabled = true;
            quantityInput.max = purchasable ? String(state.stock) : "1";

            // When quantity is 1, the minus button becomes a trash/remove action.
            var removeMode = inCart && inCartQty <= 1;
            minusButton.disabled = !inCart || !state.variantId;
            minusButton.value = removeMode ? "remove" : "decrease";
            minusButton.setAttribute("aria-label", removeMode ? "Remove from cart" : "Decrease quantity");
            minusButton.innerHTML = removeMode
                ? '<i class="fa fa-trash"></i>'
                : '<i class="fa fa-minus"></i>';

            plusButton.disabled = !inCart || !purchasable || inCartQty >= state.stock;
        }

        function setQuantity(value) {
            var max = state.stock > 0 ? state.stock : 1;
            var next = parseInt(value, 10);

            if (!Number.isFinite(next)) {
                next = 1;
            }

            next = Math.min(Math.max(next, 1), max);

            state.quantity = next;
            quantityInput.value = String(next);
            updateQuantityControls();
        }

        function clearVariant() {
            state.variantId = null;
            state.price = null;
            state.compareAtPrice = null;
            state.stock = 0;
            state.quantity = 1;

            setPrice(null, null);
            setStockDisplay();
            quantityInput.value = "1";
            updateQuantityControls();
        }

        function resetSelection(message, toneClass) {
            clearVariant();
            setMessage(message, toneClass);
        }

        function applyVariant(variant) {
            var stock = parseInt(variant.stock, 10);
            var metadata = findStaticVariant(variant.id);
            var compareAtPrice = hasPrice(variant.compareAtPrice)
                ? variant.compareAtPrice
                : (metadata ? metadata.compareAtPrice : null);

            state.variantId = variant.id === null || typeof variant.id === "undefined"
                ? null
                : String(variant.id);
            state.price = variant.price;
            state.compareAtPrice = compareAtPrice;
            state.stock = Number.isFinite(stock) && stock > 0 ? stock : 0;

            setPrice(state.price, state.compareAtPrice);
            setStockDisplay();

            var inCartQty = state.variantId ? (cartQty[state.variantId] || 0) : 0;
            state.quantity = inCartQty > 0 ? inCartQty : 1;
            quantityInput.value = String(state.quantity);
            updateQuantityControls();

            if (state.stock > 0) {
                setMessage(inCartQty > 0 ? "This item is in your cart." : "", inCartQty > 0 ? "text-success" : null);
            } else {
                setMessage(MESSAGES.outOfStock, "text-danger");
            }
        }

        function readStaticVariants() {
            if (!variantsData) {
                return [];
            }

            return Array.prototype.slice.call(
                variantsData.querySelectorAll(".product-variant-data")
            ).map(function (element) {
                return {
                    id: element.dataset.variantId,
                    price: element.dataset.price,
                    stock: element.dataset.stock,
                    compareAtPrice: element.dataset.compareAtPrice || null
                };
            });
        }

        function findStaticVariant(variantId) {
            if (variantId === null || typeof variantId === "undefined") {
                return null;
            }

            var targetId = String(variantId);
            var variants = readStaticVariants();

            for (var index = 0; index < variants.length; index += 1) {
                if (variants[index].id === targetId) {
                    return variants[index];
                }
            }

            return null;
        }

        function getSelectedAttributes() {
            var selected = {};

            selector.querySelectorAll(".variant-option:checked").forEach(function (input) {
                selected[input.name] = input.value;
            });

            return selected;
        }

        function hasCompleteSelection(selected) {
            return attributeNames.size > 0 &&
                Object.keys(selected).length === attributeNames.size;
        }

        function cancelPendingRequest() {
            requestSequence += 1;

            if (activeController) {
                activeController.abort();
                activeController = null;
            }
        }

        function loadVariant(fetchUrl) {
            cancelPendingRequest();

            var sequence = requestSequence;
            var controller = supportsAbortController ? new AbortController() : null;

            activeController = controller;
            clearVariant();
            setMessage(MESSAGES.checking, "text-muted");

            var options = controller ? { signal: controller.signal } : {};

            fetch(fetchUrl, options)
                .then(function (response) {
                    if (!response.ok) {
                        throw new Error("Variant request failed with status " + response.status);
                    }

                    return response.json();
                })
                .then(function (data) {
                    // Ignore responses from requests that are no longer the latest one.
                    if (sequence !== requestSequence) {
                        return;
                    }

                    activeController = null;

                    if (!data || data.available !== true) {
                        resetSelection(MESSAGES.unavailable, "text-danger");
                        return;
                    }

                    applyVariant({
                        id: data.variant_id,
                        price: data.price,
                        stock: data.stock,
                        compareAtPrice: data.compare_at_price
                    });
                })
                .catch(function (error) {
                    if (error && error.name === "AbortError") {
                        return;
                    }

                    if (sequence !== requestSequence) {
                        return;
                    }

                    activeController = null;
                    resetSelection(MESSAGES.requestError, "text-danger");
                });
        }

        function handleAttributeChange() {
            var selected = getSelectedAttributes();

            if (!hasCompleteSelection(selected)) {
                cancelPendingRequest();
                resetSelection(MESSAGES.selectAttributes, "text-muted");
                return;
            }

            var params = new URLSearchParams(selected);
            loadVariant(endpoint + "?" + params.toString());
        }

        function handleQuantityClick(event) {
            var button = event.target.closest("button");

            if (button !== minusButton && button !== plusButton) {
                return;
            }

            // The shared main.js quantity handler is attached during the bubble
            // phase. These are real form submit buttons (so they work without JS),
            // but in the page we stop the bubble to prevent main.js from changing
            // the visible quantity value before/against the server action.
            event.stopPropagation();

            if (button.disabled || state.variantId === null) {
                event.preventDefault();
                return;
            }

            // Allow decrease/remove even when out of stock; block increase only.
            if (button === plusButton && state.stock <= 0) {
                event.preventDefault();
            }
        }

        var cartForm = document.getElementById("cart-form");
        if (cartForm) {
            cartForm.addEventListener("submit", function (event) {
                if (cartVariantInput && state.variantId) {
                    cartVariantInput.value = state.variantId;
                    cartVariantInput.disabled = false;
                }
                if (!state.variantId) {
                    event.preventDefault();
                }
            });
        }

        function handleQuantityInput() {
            var digits = quantityInput.value.replace(/\D+/g, "");

            if (!digits) {
                quantityInput.value = "";
                state.quantity = null;
                updateQuantityControls();
                return;
            }

            var value = parseInt(digits, 10);
            var max = state.stock > 0 ? state.stock : 1;

            if (value > max) {
                value = max;
            }

            if (value < 1) {
                value = 1;
            }

            state.quantity = value;

            if (quantityInput.value !== String(value)) {
                quantityInput.value = String(value);
            }

            updateQuantityControls();
        }

        function handleQuantityBlur() {
            setQuantity(state.quantity === null ? 1 : state.quantity);
        }

        quantityGroup.addEventListener("click", handleQuantityClick, true);
        quantityInput.addEventListener("input", handleQuantityInput);
        quantityInput.addEventListener("change", handleQuantityBlur);
        quantityInput.addEventListener("blur", handleQuantityBlur);

        function storageKey() {
            return "product-variant-selection:" + window.location.pathname;
        }

        function saveSelection() {
            try {
                sessionStorage.setItem(storageKey(), JSON.stringify(getSelectedAttributes()));
            } catch (e) {}
        }

        function restoreSelection() {
            var saved;

            try {
                saved = JSON.parse(sessionStorage.getItem(storageKey()) || "null");
            } catch (e) {
                saved = null;
            }

            if (!saved) {
                return false;
            }

            var applied = false;
            optionInputs.forEach(function (input) {
                if (saved[input.name] && String(saved[input.name]) === String(input.value)) {
                    input.checked = true;
                    applied = true;
                }
            });

            return applied;
        }

        if (hasAttributes) {
            selector.addEventListener("change", function () {
                saveSelection();
                handleAttributeChange();
            });

            if (restoreSelection()) {
                handleAttributeChange();
            } else {
                resetSelection(MESSAGES.selectAttributes, "text-muted");
            }
            return;
        }

        var variants = readStaticVariants();

        if (!variants.length) {
            resetSelection(MESSAGES.noVariants, "text-danger");
            return;
        }

        // Prefer the first variant that can actually be purchased.
        var initialVariant = variants.find(function (variant) {
            return parseInt(variant.stock, 10) > 0;
        }) || variants[0];

        applyVariant(initialVariant);
    });

    // Keep the selected product tab in the URL hash so a page refresh (or a
    // shared link) opens the same tab instead of falling back to Description.
    onReady(function () {
        var tabTriggers = Array.prototype.slice.call(
            document.querySelectorAll('[data-toggle="tab"][href^="#tab-pane-"]')
        );

        if (!tabTriggers.length) {
            return;
        }

        function findTabForHash(hash) {
            for (var index = 0; index < tabTriggers.length; index += 1) {
                if (tabTriggers[index].getAttribute("href") === hash) {
                    return tabTriggers[index];
                }
            }

            return null;
        }

        function showTab(trigger) {
            if (!trigger) {
                return;
            }

            if (window.jQuery && window.jQuery.fn.tab) {
                window.jQuery(trigger).tab("show");
            } else {
                trigger.click();
            }
        }

        function updateHash(trigger) {
            var hash = trigger.getAttribute("href");

            if (!hash || hash.charAt(0) !== "#") {
                return;
            }

            // replaceState keeps the URL in sync without adding a history
            // entry for every tab switch.
            if (window.history && window.history.replaceState) {
                window.history.replaceState(null, "", hash);
            } else {
                window.location.hash = hash;
            }
        }

        tabTriggers.forEach(function (trigger) {
            var onShown = function () {
                updateHash(trigger);
            };

            // Bootstrap uses jQuery to fire this event, and jQuery custom
            // events are not delivered to native addEventListener listeners.
            if (window.jQuery) {
                window.jQuery(trigger).on("shown.bs.tab", onShown);
            } else {
                trigger.addEventListener("shown.bs.tab", onShown);
            }
        });

        var initialTab = findTabForHash(window.location.hash);

        if (!initialTab) {
            // After submitting a review the page reloads without a hash and
            // the feedback message lives inside the Reviews tab.
            var hasMessages = !!document.querySelector("#tab-pane-3 .alert");

            if (hasMessages) {
                initialTab = findTabForHash("#tab-pane-3");
            }
        }

        if (initialTab) {
            showTab(initialTab);
        }

        window.addEventListener("hashchange", function () {
            showTab(findTabForHash(window.location.hash));
        });
    });

    // Product image gallery: thumbnails select the main image and the main
    // image zooms towards the pointer while hovering.
    onReady(function () {
        var gallery = document.getElementById("product-gallery");

        if (!gallery) {
            return;
        }

        var stage = gallery.querySelector(".product-gallery-stage");

        if (!stage) {
            return;
        }

        var thumbnails = Array.prototype.slice.call(
            gallery.querySelectorAll(".product-gallery-thumb")
        );
        var carouselItems = stage.querySelectorAll(".carousel-item");
        var $stage = window.jQuery && window.jQuery.fn.carousel
            ? window.jQuery(stage)
            : null;

        function activeIndex() {
            for (var index = 0; index < carouselItems.length; index += 1) {
                if (carouselItems[index].classList.contains("active")) {
                    return index;
                }
            }

            return 0;
        }

        function setActiveThumbnail(index) {
            thumbnails.forEach(function (thumbnail, thumbnailIndex) {
                var isActive = thumbnailIndex === index;

                thumbnail.classList.toggle("active", isActive);
                thumbnail.setAttribute("aria-pressed", isActive ? "true" : "false");
            });
        }

        thumbnails.forEach(function (thumbnail) {
            thumbnail.addEventListener("click", function () {
                var index = parseInt(thumbnail.dataset.slideTo, 10);

                if (!Number.isInteger(index)) {
                    return;
                }

                setActiveThumbnail(index);

                if ($stage) {
                    $stage.carousel(index);
                }
            });
        });

        if ($stage) {
            // Keep the thumbnails in sync when the arrows are used. Bootstrap
            // fires this event through jQuery, so use the jQuery handler.
            $stage.on("slid.bs.carousel", function () {
                setActiveThumbnail(activeIndex());
            });
        }

        var images = stage.querySelectorAll(".product-gallery-image");
        var supportsPointerEvents = typeof window.PointerEvent !== "undefined";
        var enterEvent = supportsPointerEvents ? "pointerenter" : "mouseenter";
        var moveEvent = supportsPointerEvents ? "pointermove" : "mousemove";
        var leaveEvent = supportsPointerEvents ? "pointerleave" : "mouseleave";
        var zoomedImage = null;

        function isMouseEvent(event) {
            // Pointer events report the device type; only mouse gets the zoom
            // so touch scrolling is not disturbed.
            return !event.pointerType || event.pointerType === "mouse";
        }

        function setZoomOrigin(image, event) {
            var rect = stage.getBoundingClientRect();

            if (!rect.width || !rect.height) {
                return;
            }

            var x = ((event.clientX - rect.left) / rect.width) * 100;
            var y = ((event.clientY - rect.top) / rect.height) * 100;

            x = Math.max(0, Math.min(100, x));
            y = Math.max(0, Math.min(100, y));

            image.style.transformOrigin = x + "% " + y + "%";
        }

        images.forEach(function (image) {
            image.addEventListener(enterEvent, function (event) {
                if (!isMouseEvent(event)) {
                    return;
                }

                zoomedImage = image;
                setZoomOrigin(image, event);
                stage.classList.add("is-zooming");
            });

            image.addEventListener(moveEvent, function (event) {
                if (zoomedImage === image && isMouseEvent(event)) {
                    setZoomOrigin(image, event);
                }
            });

            image.addEventListener(leaveEvent, function (event) {
                if (zoomedImage !== image || !isMouseEvent(event)) {
                    return;
                }

                stage.classList.remove("is-zooming");
                image.style.transformOrigin = "";
                zoomedImage = null;
            });
        });
    });
}());
