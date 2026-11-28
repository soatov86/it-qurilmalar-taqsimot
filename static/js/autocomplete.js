// Autocomplete dropdownlar uchun klaviatura navigatsiyasi:
// ↑/↓ — tanlovni siljitish, Enter — tanlashni tasdiqlash, Esc — yopish
(function () {
    function initKeyboard(container) {
        var input = container.querySelector('input[type="text"]');
        var dropdown = container.querySelector('.ac-dropdown');
        if (!input || !dropdown) return;
        var activeIndex = -1;

        function items() {
            return Array.prototype.filter.call(
                dropdown.querySelectorAll('.ac-item'),
                function (el) { return !el.classList.contains('ac-empty'); }
            );
        }

        function clearActive() {
            activeIndex = -1;
            dropdown.querySelectorAll('.ac-item.active').forEach(function (el) {
                el.classList.remove('active');
            });
        }

        function setActive(index) {
            var list = items();
            if (list.length === 0) return;
            activeIndex = ((index % list.length) + list.length) % list.length;
            list.forEach(function (el, i) {
                el.classList.toggle('active', i === activeIndex);
            });
            list[activeIndex].scrollIntoView({ block: 'nearest' });
        }

        function isOpen() {
            return !dropdown.classList.contains('hidden');
        }

        input.addEventListener('keydown', function (e) {
            if (!isOpen()) return;
            var list = items();
            if (e.key === 'ArrowDown') {
                e.preventDefault();
                if (list.length) setActive(activeIndex + 1);
            } else if (e.key === 'ArrowUp') {
                e.preventDefault();
                if (list.length) setActive(activeIndex <= 0 ? list.length - 1 : activeIndex - 1);
            } else if (e.key === 'Enter') {
                // Tanlov ochiq bo'lsa Enter birinchi/tanlangan elementni tanlaydi
                // (formani tasodifan yubormaslik uchun)
                if (list.length) {
                    e.preventDefault();
                    var target = activeIndex >= 0 ? list[activeIndex] : list[0];
                    // Mavjud mousedown handlerini qo'zg'atamiz: qiymat, hidden id,
                    // avto-to'ldirish kabi barcha mantiq shu yerda ishlaydi
                    target.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }));
                    clearActive();
                }
            } else if (e.key === 'Escape') {
                dropdown.classList.add('hidden');
                clearActive();
            }
        });

        // Ro'yxat qayta tuzilganda (yangi yozuv) tanlovni tiklash
        input.addEventListener('input', function () {
            clearActive();
        });
    }

    function initAll() {
        document.querySelectorAll('.autocomplete').forEach(initKeyboard);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initAll);
    } else {
        initAll();
    }
})();