// ─── Tab Switching ───
document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll(".tabs").forEach(function (tabGroup) {
        var btns = tabGroup.querySelectorAll(".tab-btn");
        btns.forEach(function (btn) {
            btn.addEventListener("click", function () {
                var tab = this.dataset.tab;
                btns.forEach(function (b) { b.classList.remove("active"); });
                this.classList.add("active");
                var parent = tabGroup.parentElement;
                parent.querySelectorAll(".tab-content").forEach(function (tc) {
                    tc.classList.remove("active");
                });
                var target = parent.querySelector("#tab-" + tab);
                if (target) target.classList.add("active");
            });
        });
    });

    // ─── Flash auto-dismiss ───
    document.querySelectorAll(".flash").forEach(function (el) {
        setTimeout(function () { el.style.opacity = "0"; }, 5000);
        setTimeout(function () { el.remove(); }, 5500);
    });

    // ─── Scan input auto-submit ───
    var scanInput = document.querySelector("#scan-form input[name='scan_code']");
    if (scanInput) {
        scanInput.addEventListener("keydown", function (e) {
            if (e.key === "Enter") {
                e.preventDefault();
                document.getElementById("scan-form").submit();
            }
        });
        scanInput.focus();
    }

    // ─── Component search filter (outbound page) ───
    var compSelect = document.getElementById("component-select");
    if (compSelect) {
        var searchBox = document.createElement("input");
        searchBox.type = "text";
        searchBox.placeholder = "输入名称或LCSC编号筛选...";
        searchBox.className = "w-full";
        searchBox.style.cssText = "padding:7px 10px;border:1px solid #d0d5dd;border-radius:6px;font-size:13px;margin-bottom:8px;";
        compSelect.parentNode.insertBefore(searchBox, compSelect);

        var allOptions = Array.from(compSelect.options).slice(1);
        searchBox.addEventListener("input", function () {
            var q = this.value.toLowerCase();
            compSelect.innerHTML = '<option value="">— 搜索并选择器件 —</option>';
            allOptions.forEach(function (opt) {
                if (opt.text.toLowerCase().includes(q)) {
                    compSelect.appendChild(opt.cloneNode(true));
                }
            });
        });

        // 点击选项后高亮
        compSelect.addEventListener("change", function () {
            if (this.value) {
                this.style.borderColor = "#27ae60";
            } else {
                this.style.borderColor = "#d0d5dd";
            }
        });
    }
});


// ───


// ——— Outbound warehouse filter ———
var whSelect = document.getElementById('outbound-warehouse');
var compSelect = document.getElementById('component-select');
var allOptions = [];
if (whSelect && compSelect) {
    // Save all options
    allOptions = Array.from(compSelect.options).slice(1);
    function filterComponents() {
        var wh = whSelect.value;
        compSelect.innerHTML = '<option value="">— 搜索并选择器件 —</option>';
        allOptions.forEach(function(opt) {
            if (!wh || opt.getAttribute('data-warehouse') === wh) {
                compSelect.appendChild(opt.cloneNode(true));
            }
        });
    }
    whSelect.addEventListener('change', filterComponents);
}
