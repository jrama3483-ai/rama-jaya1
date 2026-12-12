PERMS = {
    "admin": {"*"},
    "dokter": {"dashboard", "patient.view", "patient.allergy", "queue.view", "emr.view", "emr.write", "drugs.view", "schedule.view"},
    "resepsionis": {"dashboard", "patient.view", "patient.write", "queue.view", "queue.write", "emr.view",
                    "billing.view", "billing.pay", "schedule.view", "services.view"},
}
MENU = [("Dashboard", "/", "dashboard"), ("Pasien", "/patients", "patient.view"), ("Antrean", "/queue", "queue.view"),
        ("Kasir", "/billing", "billing.view"), ("Jadwal Dokter", "/master/doctors", "schedule.view"),
        ("Obat", "/master/drugs", "drugs.view"), ("Layanan & Tarif", "/master/services", "services.view"),
        ("Pengguna", "/users", "users.manage")]
ROLES = ["admin", "dokter", "resepsionis"]

def can(role, perm): return "*" in PERMS.get(role, ()) or perm in PERMS.get(role, ())
