-- Test scene for the construction-stage models, step 1: run once in a new game, state GameCore_Tuner.
-- Founds a city where the settler stands, unlocks the wonder and clears a plot; then run step 2.
local player = Players[0]
local settler
for _, unit in player:GetUnits():Members() do
    if GameInfo.Units[unit:GetType()].UnitType == "UNIT_SETTLER" then settler = unit end
end
local x, y = settler:GetX(), settler:GetY()
local city = player:GetCities():Create(x, y)
player:GetUnits():Destroy(settler)

local function clear(plot)
    ResourceBuilder.SetResourceType(plot, -1)
    TerrainBuilder.SetFeatureType(plot, -1)
    TerrainBuilder.SetTerrainType(plot, GameInfo.Terrains["TERRAIN_GRASS"].Index)
end

-- South of the centre first, so the city does not stand in front of the model.
local site
for _, direction in ipairs({ 2, 3, 1, 4, 0, 5 }) do
    local plot = Map.GetAdjacentPlot(x, y, direction)
    if not site and plot and not plot:IsWater() and not plot:IsImpassable() then site = plot end
end
clear(site)
for direction = 0, 5 do
    local plot = Map.GetAdjacentPlot(site:GetX(), site:GetY(), direction)
    if plot and not plot:IsWater() and not plot:IsImpassable() and not plot:IsCity() then clear(plot) end
end
player:GetCulture():SetCivic(GameInfo.Civics["CIVIC_MYSTICISM"].Index, true)
Game:SetProperty("SORIN_VIEW_X", site:GetX())
Game:SetProperty("SORIN_VIEW_Y", site:GetY())
print("SITE", site:GetX(), site:GetY())
