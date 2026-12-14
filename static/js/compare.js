/* ==========================================================================
   MultiShop - Compare
   --------------------------------------------------------------------------
   The compare list itself is stored by Django in request.session (see
   products.views.CompareManagerView / CompareProductsView). This file only:

     1. submits products to the existing compare endpoint,
     2. enhances the server-rendered compare table (attribute rows + diff
        highlighting),
     3. adds a Compare button on product detail pages,
     4. loads compare.css on every page.
   ========================================================================== */

(function () {
    'use strict';

    if (window.MULTISHOP_COMPARE_LOADED) {
        return;
    }
    window.MULTISHOP_COMPARE_LOADED = true;

    var DEFAULTS = {
        compareUrl: '/products/compare/',
        managerUrl: '/products/compare-managers/',
        max: 4,
        placeholder: ''
    };

    var config = Object.assign({}, DEFAULTS, window.MULTISHOP_COMPARE_CONFIG || {});
    var MAX = parseInt(config.max, 10) || 4;
    var LEGACY_KEY = 'multishop:compare:v1';

    /* ------------------------------------------------------------------ */
    /* Stylesheet                                                          */
    /* ------------------------------------------------------------------ */

    (function injectStylesheet() {
        var script = document.currentScript || document.querySelector('script[src*="compare.js"]');
        if (!script) {
            return;
        }

        var src = script.src || '';
        if (src.indexOf('compare.js') === -1) {
            return;
        }
        if (document.querySelector('link[data-compare-css]')) {
            return;
        }

        var link = document.createElement('link');
        link.rel = 'stylesheet';
        link.href = src.replace(/compare\.js(\?.*)?$/, 'compare.css');
        link.setAttribute('data-compare-css', '');
        document.head.appendChild(link);
    })();

    /* ------------------------------------------------------------------ */
    /* Helpers                                                             */
    /* ------------------------------------------------------------------ */

    function esc(value) {
        return String(value === undefined || value === null ? '' : value).replace(/[&<>"']/g, function (character) {
            return {
                '&': '&amp;',
                '<': '&lt;',
                '>': '&gt;',
                '"': '&quot;',
                "'": '&#39;'
            }[character];
        });
    }

    function text(element) {
        return element ? String(element.textContent || '').replace(/\s+/g, ' ').trim() : '';
    }

    function parseProductUrl(url) {
        var match = String(url || '').match(/\/detail\/(\d+)\/([^\/?#]+)/);
        return match ? { id: match[1], slug: match[2] } : null;
    }

    function csrfToken() {
        var input = document.querySelector('input[name="csrfmiddlewaretoken"]');
        if (input && input.value) {
            return input.value;
        }

        var match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
        return match ? decodeURIComponent(match[1]) : '';
    }

    /* ------------------------------------------------------------------ */
    /* Toast                                                               */
    /* ------------------------------------------------------------------ */

    function toast(message) {
        if (!message) {
            return;
        }

        var element = document.getElementById('compare-toast');
        if (!element) {
            element = document.createElement('div');
            element.id = 'compare-toast';
            element.className = 'compare-toast';
            element.setAttribute('role', 'status');
            element.setAttribute('aria-live', 'polite');
            document.body.appendChild(element);
        }

        element.textContent = message;
        element.classList.add('is-visible');
        clearTimeout(element._timer);
        element._timer = setTimeout(function () {
            element.classList.remove('is-visible');
        }, 2200);
    }

    /* ------------------------------------------------------------------ */
    /* Submit a product to the existing compare endpoint                   */
    /* ------------------------------------------------------------------ */

    function submitProduct(productId) {
        if (!productId) {
            return false;
        }

        var form = document.createElement('form');
        form.method = 'post';
        form.action = config.managerUrl;
        form.style.display = 'none';

        var token = csrfToken();
        if (token) {
            var csrf = document.createElement('input');
            csrf.type = 'hidden';
            csrf.name = 'csrfmiddlewaretoken';
            csrf.value = token;
            form.appendChild(csrf);
        }

        var id = document.createElement('input');
        id.type = 'hidden';
        id.name = 'product_id';
        id.value = productId;
        form.appendChild(id);

        document.body.appendChild(form);
        form.submit();
        return true;
    }

    function currentDetailId() {
        var match = window.location.pathname.match(/\/detail\/(\d+)\//);
        return match ? match[1] : '';
    }

    function findProductId(trigger) {
        var explicit = trigger.getAttribute('data-product-id');
        if (explicit) {
            return explicit;
        }

        var scope = trigger.closest('.product-list-item, .product-item, .modal-content, .card');
        if (scope) {
            var link = scope.querySelector('a[href*="/detail/"]');
            var info = parseProductUrl(link ? link.href : '');
            if (info) {
                return info.id;
            }
        }

        // Only the button this script injects into the detail page falls back
        // to the product in the current URL. Placeholder cards (no real link)
        // must not add the page's own product by mistake.
        if (trigger.hasAttribute('data-compare-add')) {
            return currentDetailId();
        }

        return '';
    }

    function isCompareTrigger(element) {
        if (element.hasAttribute('data-compare-add')) {
            return true;
        }

        // Real forms (the grid compare button) must be left alone so Django
        // receives the POST and updates the session.
        if (element.closest('form')) {
            return false;
        }

        if (element.tagName !== 'A') {
            return false;
        }

        var href = element.getAttribute('href');
        if (href !== null && href !== '' && href !== '#') {
            return false;
        }

        if (element.querySelector('i.fa-sync-alt')) {
            return true;
        }
        if (element.classList.contains('js-compare')) {
            return true;
        }

        return text(element).toLowerCase().indexOf('compare') !== -1;
    }

    /* ------------------------------------------------------------------ */
    /* Compare page: attribute rows + differing rows                       */
    /* ------------------------------------------------------------------ */

    function productIdsFromTable(table) {
        return Array.prototype.map.call(
            table.querySelectorAll('thead .compare-product[data-product-id]'),
            function (cell) {
                return cell.getAttribute('data-product-id');
            }
        );
    }

    function collectAttributeRows(ids) {
        var data = window.MULTISHOP_COMPARE_ATTRIBUTES || {};
        var names = [];
        var values = {};

        ids.forEach(function (id, index) {
            (data[id] || []).forEach(function (pair) {
                if (!Array.isArray(pair) || pair.length < 2) {
                    return;
                }

                var name = String(pair[0] || '').trim();
                var value = String(pair[1] || '').trim();
                if (!name || !value) {
                    return;
                }

                if (names.indexOf(name) === -1) {
                    names.push(name);
                    values[name] = ids.map(function () {
                        return [];
                    });
                }

                if (values[name][index].indexOf(value) === -1) {
                    values[name][index].push(value);
                }
            });
        });

        return names.map(function (name) {
            return {
                name: name,
                label: name.charAt(0).toUpperCase() + name.slice(1),
                values: values[name]
            };
        });
    }

    function appendAttributeRows(table) {
        var tbody = table.tBodies[0];
        if (!tbody) {
            return;
        }

        collectAttributeRows(productIdsFromTable(table)).forEach(function (row) {
            var tr = document.createElement('tr');
            tr.className = 'compare-row';

            var label = document.createElement('th');
            label.className = 'compare-row-label';
            label.textContent = row.label;
            tr.appendChild(label);

            row.values.forEach(function (list) {
                var td = document.createElement('td');
                td.innerHTML = list.length
                    ? list.map(function (value) {
                        return '<span>' + esc(value) + '</span>';
                    }).join(', ')
                    : '<span class="text-muted">&mdash;</span>';
                tr.appendChild(td);
            });

            tbody.appendChild(tr);
        });
    }

    function highlightDifferences(table) {
        Array.prototype.forEach.call(table.tBodies[0] ? table.tBodies[0].rows : [], function (row) {
            var cells = Array.prototype.slice.call(row.cells).filter(function (cell) {
                return cell.tagName === 'TD';
            });

            if (cells.length < 2) {
                return;
            }

            var first = text(cells[0]);
            var differs = cells.some(function (cell) {
                return text(cell) !== first;
            });

            row.classList.toggle('compare-row--diff', differs);
        });
    }

    function clearCompareList(button) {
        var table = document.getElementById('compare-table');
        if (!table) {
            return;
        }

        var ids = productIdsFromTable(table);
        if (!ids.length) {
            return;
        }

        if (button) {
            button.disabled = true;
        }

        var token = csrfToken();
        var chain = Promise.resolve();

        ids.forEach(function (id) {
            chain = chain.then(function () {
                var body = 'product_id=' + encodeURIComponent(id);

                return fetch(config.managerUrl, {
                    method: 'POST',
                    credentials: 'same-origin',
                    headers: token
                        ? { 'Content-Type': 'application/x-www-form-urlencoded', 'X-CSRFToken': token }
                        : { 'Content-Type': 'application/x-www-form-urlencoded' },
                    body: body
                });
            });
        });

        chain.then(function () {
            window.location.reload();
        }).catch(function () {
            if (button) {
                button.disabled = false;
            }
            toast('Could not clear the compare list. Please try again.');
        });
    }

    function initComparePage() {
        var table = document.getElementById('compare-table');
        if (!table) {
            return;
        }

        appendAttributeRows(table);
        highlightDifferences(table);

        var clearButton = document.querySelector('[data-compare-clear]');
        if (clearButton) {
            clearButton.addEventListener('click', function (event) {
                event.preventDefault();
                clearCompareList(clearButton);
            });
        }
    }

    /* ------------------------------------------------------------------ */
    /* One-time import of selections made by the old localStorage version  */
    /* ------------------------------------------------------------------ */

    function readLegacyIds() {
        try {
            var raw = window.localStorage.getItem(LEGACY_KEY);
            if (!raw) {
                return [];
            }

            var list = JSON.parse(raw);
            if (!Array.isArray(list)) {
                return [];
            }

            var ids = [];
            list.forEach(function (item) {
                if (!item || item.id === undefined || item.id === null) {
                    return;
                }
                var value = String(item.id);
                if (!/^\d+$/.test(value) || ids.indexOf(value) !== -1) {
                    return;
                }
                ids.push(value);
            });

            return ids.slice(0, MAX);
        } catch (error) {
            return [];
        }
    }

    function clearLegacy() {
        try {
            window.localStorage.removeItem(LEGACY_KEY);
        } catch (error) {
            /* ignore */
        }
    }

    function migrateLegacySelection() {
        if (!document.getElementById('compare-root')) {
            return;
        }

        // Already using the session-backed list; drop the old browser copy.
        if (document.getElementById('compare-table')) {
            clearLegacy();
            return;
        }

        var ids = readLegacyIds();
        if (!ids.length) {
            clearLegacy();
            return;
        }

        var token = csrfToken();
        if (!token) {
            return;
        }

        // Remove the old copy first: the endpoint toggles ids, so retrying a
        // partial import later would remove what was already added.
        clearLegacy();

        var chain = Promise.resolve();
        ids.forEach(function (id) {
            chain = chain.then(function () {
                return fetch(config.managerUrl, {
                    method: 'POST',
                    credentials: 'same-origin',
                    headers: {
                        'Content-Type': 'application/x-www-form-urlencoded',
                        'X-CSRFToken': token
                    },
                    body: 'product_id=' + encodeURIComponent(id)
                }).then(function (response) {
                    if (!response.ok && response.status !== 404) {
                        throw new Error('Compare request failed with ' + response.status);
                    }
                });
            });
        });

        chain.then(function () {
            window.location.reload();
        }).catch(function () {
            toast('Could not restore your previous compare selection.');
        });
    }

    /* ------------------------------------------------------------------ */
    /* Global click delegation                                             */
    /* ------------------------------------------------------------------ */

    function initGlobal() {
        document.addEventListener('click', function (event) {
            if (!event.target || !event.target.closest) {
                return;
            }
            if (event.target.closest('#compare-root')) {
                return;
            }

            var trigger = event.target.closest('a, button');
            if (!trigger || !isCompareTrigger(trigger)) {
                return;
            }

            var productId = findProductId(trigger);
            event.preventDefault();

            if (!productId) {
                toast('This product cannot be added to compare right now.');
                return;
            }

            submitProduct(productId);
        });
    }

    /* ------------------------------------------------------------------ */
    /* Boot                                                                */
    /* ------------------------------------------------------------------ */

    function init() {
        migrateLegacySelection();
        initComparePage();
        initGlobal();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }

    window.MultiShopCompare = {
        add: submitProduct,
        max: MAX,
        url: config.compareUrl
    };
})();
