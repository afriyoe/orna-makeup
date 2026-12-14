-- ORNA Makeup: pasang makeup ke SEMUA karakter sekaligus (jalankan di Command Bar Studio, mode Edit / tidak sedang Play).
-- 1) Buat folder "ORNA_Makeup" di Workspace, taruh decal makeup (mis. Face_01) di dalamnya. Boleh lebih dari 1 decal.
-- 2) View > Command Bar, tempel seluruh kode ini, tekan Enter.
-- 3) Tekan Play.
-- Jalankan lagi kapan saja: makeup ORNA yang lama otomatis diganti dengan isi folder ORNA_Makeup yang baru.

local HAPUS_MAKEUP_BAWAAN = true -- true = makeup bawaan karakter dihapus supaya makeup kita terlihat jelas (maks 6 decal per karakter)

local CHS = game:GetService("ChangeHistoryService")
local src = workspace:FindFirstChild("ORNA_Makeup")
if not src then
	warn("ORNA: buat folder 'ORNA_Makeup' di Workspace lalu taruh decal (Face_01) di dalamnya.")
	return
end

local decals = {}
for _, d in src:GetChildren() do
	if d:IsA("Decal") then
		table.insert(decals, d)
	end
end
if #decals == 0 then
	warn("ORNA: folder ORNA_Makeup belum berisi Decal (ikon gambar biru).")
	return
end

CHS:SetWaypoint("ORNA sebelum pasang makeup")
local jumlah = 0
for _, f in workspace:GetDescendants() do
	if f.Name == "Makeup" and not f:IsA("Decal") and f ~= src and not f:IsDescendantOf(src) then
		for _, lama in f:GetChildren() do
			if lama:IsA("Decal") and (HAPUS_MAKEUP_BAWAAN or lama:GetAttribute("ORNA")) then
				lama:Destroy()
			end
		end
		for _, d in decals do
			local c = d:Clone()
			c:SetAttribute("ORNA", true)
			c.Parent = f
		end
		jumlah += 1
	end
end
CHS:SetWaypoint("ORNA pasang makeup")
print(("ORNA: %d decal dipasang ke %d karakter. Tekan Play untuk melihat."):format(#decals, jumlah))
