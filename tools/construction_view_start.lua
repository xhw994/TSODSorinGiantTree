-- Step 2, state InGame: start the wonder the normal way and bring the camera to it.
-- On 2026-11-29 the map still showed the finished tree here; the construction models never appeared.
local city = Players[Game.GetLocalPlayer()]:GetCities():GetCapitalCity()
local x, y = Game:GetProperty("SORIN_VIEW_X"), Game:GetProperty("SORIN_VIEW_Y")
local parameters = {}
parameters[CityOperationTypes.PARAM_BUILDING_TYPE] = GameInfo.Buildings["BUILDING_SORIN_GREAT_TREE"].Hash
parameters[CityOperationTypes.PARAM_X] = x
parameters[CityOperationTypes.PARAM_Y] = y
parameters[CityOperationTypes.PARAM_INSERT_MODE] = CityOperationTypes.VALUE_EXCLUSIVE
print("can start", tostring(CityManager.CanStartOperation(city, CityOperationTypes.BUILD, parameters)), x, y)
CityManager.RequestOperation(city, CityOperationTypes.BUILD, parameters)
UI.DeselectAllUnits()
UI.LookAtPlot(x, y)
UI.SetMapZoom(0.0, 0.0, 0.0)
