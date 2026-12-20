# ESP32-S3 wall plate

[plate.scad](plate.scad) defines the optional mounting plate for the ESP32-S3
Reverse TFT Feather, Power Relay FeatherWing and sCharge S39. The model lists
the screw sizes and heat-set inserts.

With OpenSCAD on your PATH, run this command from the `case` directory.

```sh
openscad -o plate.stl plate.scad
```

On Windows, [exportSTLs.bat](exportSTLs.bat) exports the same plate.
Print with the flat back on the bed. See the [ESP32 wiring guide](../esp32/docs/wiring.md)
for the controller connections.

## HVAC wiring

* Example ERV setup
	* COM = ERV contact 1 (e.g. Lifebreath ON)
	* NO = ERV contact 2 (e.g. Lifebreath LO or HI)
	* Notes
 		* Open relay -> do nothing
   		* Closed relay -> short two ERV contacts
	* Ensure that ERV is in standby mode (e.g. Lifebreath set to fan speed 0 or short the RED/ON contacts, see manual)
* Example damper setup (not tested)
	* COM = Damper contact 1
	* NO = 24 VAC transformer
	* Connect the other transformer lead to damper contact 2
 	* Notes
  		* Relay is in series with the damper
		* Open relay -> no power to damper
		* Closed relay -> 24VAC to damper (ensure that your relay is properly rated)
  		* Ensure that you have a NC damper
