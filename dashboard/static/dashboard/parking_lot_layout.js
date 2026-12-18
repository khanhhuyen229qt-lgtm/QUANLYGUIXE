let veDangChon = null;   // nhớ vé đang chọn, null = chưa chọn

// Bấm vào ô có xe
document.querySelectorAll(".o[data-ticket]").forEach(function (o) {
    o.addEventListener("click", function () {
        document.querySelectorAll(".o.dang-chon").forEach(function (x) {
            x.classList.remove("dang-chon");
        });

        if (veDangChon === o) {
            veDangChon = null;
            return;
        }

        o.classList.add("dang-chon");
        veDangChon = o;
    });
});

// Bấm vào ô trống
document.querySelectorAll(".o[data-trong]").forEach(function (o) {
    o.addEventListener("click", function () {
        if (veDangChon === null) return;

        const cauHoi = "Chuyển xe " + veDangChon.dataset.bienSo +
                       " sang ô " + o.dataset.ma + "?";
        if (!confirm(cauHoi)) return;

        document.getElementById("o-ticket").value = veDangChon.dataset.ticket;
        document.getElementById("o-slot").value = o.dataset.slot;
        document.getElementById("form-doi-cho").submit();
    });
});