--[[
ORNA Makeup – uji makeup di banyak kepala Roblox sekaligus (Studio)

CARA PAKAI
1. Buka place kosong / MakeupBeta.rbxl di Roblox Studio.
2. Home → Import 3D → pilih file FBX dari dashboard. Buat Folder "ORNA_Makeup" di Workspace dan taruh Decal-nya
   (mis. Face_01) di dalamnya — atau ganti nama Model hasil import jadi "ORNA_Makeup". Script mengambil semua Decal
   yang punya WrapTextureTransfer di dalamnya.
3. Taruh script ini di ServerScriptService (Script biasa).
4. Tekan Play. Baris depan = DENGAN makeup, baris belakang = TANPA makeup (pembanding).
   Kepala diambil langsung dari katalog Roblox lewat HumanoidDescription (tidak menyalin mesh siapa pun).

Logika menempel makeup = sama dengan script resmi MakeupBeta.rbxl dari Roblox
(AssetService:ComposeDecalAsync + WrapTextureTransfer di Head).
]]

local Players = game:GetService("Players")
local AssetService = game:GetService("AssetService")
local MarketplaceService = game:GetService("MarketplaceService")

-- ===== Daftar kepala uji (id aset Head/DynamicHead atau id Bundle). Tambah/ubah sesukamu. =====
local HEADS = {
	-- Zeslin (grup ZESLINxLUAN) – cewek
	{ label = "Zeslin blue eyes lenses", asset = 128953057286233 },
	{ label = "Zeslin big eyes", asset = 96084348207401 },
	{ label = "Zeslin doll face", asset = 134147336092277 },
	{ label = "Zeslin moving eyes brown", asset = 131214664438036 },
	{ label = "Zeslin gothic girl", asset = 81505990915843 },
	{ label = "Zeslin chibi anime girl", bundle = 230438197254986 },
	-- Zeslin – cowok
	{ label = "Zeslin boy face", asset = 81733863546121 },
	{ label = "Zeslin boy moving eyes", asset = 115262181217385 },
	{ label = "Zeslin European boy", asset = 130865428522387 },
	-- Kepala populer lain
	{ label = "Faceless Makeup Head (vhaega)", bundle = 597797 },
	{ label = "Sleek Tired Girl (42ider)", bundle = 13407275988460 },
	{ label = "Chocolate Yum Girl (BAERI)", bundle = 133764745333371 },
	{ label = "Chibi Doll Girl (EggEggo)", bundle = 6470 },
	{ label = "VVinner Zeslin boy korean", bundle = 18192133857158 },
	{ label = "ROBLOX Girl", bundle = 108 },
	{ label = "ROBLOX Boy", bundle = 109 },
	-- Permintaan Des 2026
	{ label = "Realistic Zeslin boy (VVinner)", bundle = 270725561525593 },
	{ label = "Faceless Baddie Makeup Doll", bundle = 121593389387479 },
	-- Aksesori wajah (tipe Hat) dipasang di atas kepala dasar
	{ label = "Zeslin BOY face MAKEUP (aksesori)", accessory = 90890980630324, base = { bundle = 270725561525593 } },
	{ label = "zeslin makeup (aksesori)", accessory = 117224491980509, base = { bundle = 121593389387479 } },
}
local COLUMNS = 5          -- karakter per baris
local SPACING = 8          -- jarak antar karakter kiri-kanan (stud)
local ROW_GAP = 10         -- jarak antar baris depan-belakang (stud)
local START_Z = -18        -- barisan berdiri di depan SpawnLocation (bukan di atasnya)
local GROUND_Y = 0.5       -- tinggi permukaan Baseplate
local SHOW_COMPARE = false -- true = tiap kepala juga dibuat versi TANPA makeup (di sebelahnya)
local MAKEUP_MODEL_NAME = "ORNA_Makeup"
local folder -- dibuat di bawah

local HEAD_TYPES = { [17] = true, [79] = true } -- Head, DynamicHead
-- warna kulit bergantian per kolom (terang, sedang, sawo matang, gelap) supaya kontras makeup bisa dicek
local SKINS = { Color3.fromRGB(255, 224, 200), Color3.fromRGB(234, 184, 146), Color3.fromRGB(176, 120, 82), Color3.fromRGB(96, 60, 40) }

local function resolveHeadId(entry)
	if entry.accessory then
		return entry.base and resolveHeadId(entry.base) or 0
	end
	if entry.asset then
		return entry.asset
	end
	local ok, details = pcall(AssetService.GetBundleDetailsAsync, AssetService, entry.bundle)
	if not ok then
		warn("[ORNA] bundle gagal dibaca", entry.label, details)
		return nil
	end
	for _, item in details.Items do
		if item.Type == "Asset" then
			local okInfo, info = pcall(MarketplaceService.GetProductInfo, MarketplaceService, item.Id)
			if okInfo and HEAD_TYPES[info.AssetTypeId] then
				return item.Id
			end
		end
	end
	warn("[ORNA] tidak ada kepala di bundle", entry.label)
	return nil
end

local function makeLabel(model, text, color)
	local head = model:FindFirstChild("Head")
	if not head then return end
	local gui = Instance.new("BillboardGui")
	gui.Size = UDim2.fromOffset(160, 26)
	gui.StudsOffset = Vector3.new(0, 2.2, 0)
	gui.MaxDistance = 60
	gui.AlwaysOnTop = false
	local t = Instance.new("TextLabel")
	t.Size = UDim2.fromScale(1, 1)
	t.BackgroundTransparency = 1
	t.TextScaled = true
	t.Font = Enum.Font.GothamBold
	t.TextColor3 = color
	t.TextStrokeTransparency = 0.4
	t.Text = text
	t.Parent = gui
	gui.Parent = head
end

local function contentIfNonNone(c)
	if c == Content.none then return nil end
	return c
end

-- sama seperti composeMakeupWithMixedBounds di script resmi Roblox
local function composeMakeup(layers)
	local transfers, unionMin, unionMax = {}, Vector2.new(math.huge, math.huge), Vector2.new(-math.huge, -math.huge)
	for i, decal in layers do
		local wtt = decal:FindFirstChildWhichIsA("WrapTextureTransfer")
		transfers[i] = wtt
		unionMin = unionMin:Min(wtt.UVMinBound)
		unionMax = unionMax:Max(wtt.UVMaxBound)
	end
	local extent = unionMax - unionMin
	local info = {}
	for i, decal in layers do
		local lmin, lmax = transfers[i].UVMinBound, transfers[i].UVMaxBound
		local e = {
			ColorMap = contentIfNonNone(decal.TextureContent),
			NormalMap = contentIfNonNone(decal.NormalMapContent),
			MetalnessMap = contentIfNonNone(decal.MetalnessMapContent),
			RoughnessMap = contentIfNonNone(decal.RoughnessMapContent),
		}
		if lmin ~= unionMin or lmax ~= unionMax then
			e.UVScale = (lmax - lmin) / extent
			e.UVOffset = Vector2.new(lmin.X - unionMin.X, unionMax.Y - lmax.Y) / extent
		end
		table.insert(info, e)
	end
	local out = Instance.new("Decal")
	out.Name = "MakeupDecal"
	AssetService:ComposeDecalAsync(out, info)
	local wt = transfers[1]:Clone()
	wt.UVMinBound, wt.UVMaxBound = unionMin, unionMax
	wt.Parent = out
	return out
end

local function collectMakeupDecals()
	local src = workspace:WaitForChild(MAKEUP_MODEL_NAME, 10)
	if not src then
		warn("[ORNA] Model '" .. MAKEUP_MODEL_NAME .. "' tidak ada di Workspace. Import FBX dulu & ganti namanya.")
		return {}
	end
	local list = {}
	for _, d in src:GetDescendants() do
		if d:IsA("Decal") and d:FindFirstChildWhichIsA("WrapTextureTransfer") then
			table.insert(list, d)
		end
	end
	table.sort(list, function(a, b)  -- face dulu, lalu eyes, lalu lips (urutan tumpuk)
		local function rank(n)
			n = string.lower(n)
			return (string.find(n, "face") and 0) or (string.find(n, "eye") and 1) or 2
		end
		if rank(a.Name) == rank(b.Name) then return a.Name < b.Name end
		return rank(a.Name) < rank(b.Name)
	end)
	print(("[ORNA] %d decal makeup ditemukan"):format(#list))
	return list
end

local function spawnCharacter(headId, pos, label, withMakeup, decals, accessory, skin)
	local desc = Instance.new("HumanoidDescription")
	if skin then
		desc.HeadColor, desc.TorsoColor, desc.LeftArmColor, desc.RightArmColor, desc.LeftLegColor, desc.RightLegColor = skin, skin, skin, skin, skin, skin
	end
	if headId and headId ~= 0 then desc.Head = headId end
	if accessory then desc.HatAccessory = tostring(accessory) end
	local ok, model = pcall(Players.CreateHumanoidModelFromDescription, Players, desc, Enum.HumanoidRigType.R15)
	if not ok then
		warn("[ORNA] gagal membuat karakter", label, model)
		return
	end
	model.Name = label
	for _, p in model:GetDescendants() do
		if p:IsA("BasePart") then p.Anchored = true; p.CanCollide = false end
	end
	model:PivotTo(CFrame.new(pos) * CFrame.Angles(0, math.pi, 0)) -- menghadap ke arah SpawnLocation
	model.Parent = folder
	-- turunkan/naikkan supaya kaki tepat di lantai (tinggi badan tiap bundle beda-beda)
	local cf, size = model:GetBoundingBox()
	local bottom = cf.Position.Y - size.Y / 2
	model:PivotTo(model:GetPivot() + Vector3.new(0, GROUND_Y - bottom, 0))
	makeLabel(model, label, withMakeup and Color3.fromRGB(255, 120, 180) or Color3.fromRGB(220, 220, 220))
	if withMakeup and #decals > 0 then
		local clones = {}
		for _, d in decals do table.insert(clones, d:Clone()) end
		local okC, composed = pcall(composeMakeup, clones)
		if okC then
			composed.Parent = model:WaitForChild("Head")
		else
			warn("[ORNA] compose gagal", label, composed)
		end
	end
end

local decals = collectMakeupDecals()
local old = workspace:FindFirstChild("ORNA_TesKarakter")
if old then old:Destroy() end
folder = Instance.new("Folder")
folder.Name = "ORNA_TesKarakter"
folder.Parent = workspace

local slots = {}
for i, entry in HEADS do
	table.insert(slots, { entry = entry, makeup = true, i = i })
	if SHOW_COMPARE then table.insert(slots, { entry = entry, makeup = false, i = i }) end
end
for n, slot in slots do
	local col = (n - 1) % COLUMNS
	local row = math.floor((n - 1) / COLUMNS)
	local x = (col - (COLUMNS - 1) / 2) * SPACING
	local pos = Vector3.new(x, 10, START_Z - row * ROW_GAP)
	task.spawn(function()
		local id = resolveHeadId(slot.entry)
		if id == nil then return end
		local skin = SKINS[(slot.i - 1) % #SKINS + 1]
		local label = slot.makeup and slot.entry.label or (slot.entry.label .. " (tanpa)")
		spawnCharacter(id, pos, label, slot.makeup, decals, slot.entry.accessory, skin)
	end)
end
print(("[ORNA] Tes makeup: %d karakter, %d per baris, di depan SpawnLocation."):format(#slots, COLUMNS))
