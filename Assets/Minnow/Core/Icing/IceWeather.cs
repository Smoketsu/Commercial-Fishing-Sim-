using System;

namespace Minnow.Icing
{
    public enum Sky : byte { Storm, DryCold, Mild, Paused }

    // Stand-in for the ocean and vessel owner. Decides how much spray arrives and how fast it freezes.
    // Nothing here reads particles, the camera or the screen.
    public struct IceWeather
    {
        public double
            AirC,       // deg C, air temperature
            SeaC,       // deg C, water temperature
            Wind,       // m/s, true wind speed
            From,       // deg, compass direction the wind and swell come from
            Spray,      // 0..1, how much spray the sea state can throw aboard
            Rate;       // multiplier on real icing speed. The drill squeezes an hour into minutes
        public const double
            FreezeC = -1.8,     // deg C, freezing point used for sea water
            Growth = .04,       // cm/h of ice per unit of the predictor below. Game tuning
            Density = 890,      // kg/m^3, sea ice
            Flux = .02;         // kg/m^2/s, most spray water that can reach a fully exposed face

        public static IceWeather Get(Sky sky)
        {
            var w = new IceWeather { AirC = -12, SeaC = 2, Wind = 20, From = 70, Spray = 1, Rate = 6 };
            if (sky == Sky.DryCold) w.Spray = 0;
            if (sky == Sky.Mild) { w.AirC = 6; w.SeaC = 9; }
            if (sky == Sky.Paused) w.Rate = 0;
            return w;
        }

        // The Overland (1990) predictor NOAA uses: wind times cold, eased by warm water.
        // Source: ocean.weather.gov/freezingSpray, 2024 workshop slides, page 19.
        // NOAA then fits a curve to icing rates. The game uses the plain Growth multiplier instead, so it is not a forecast.
        public double Predictor => AirC >= FreezeC ? 0 :
            Math.Max(0, Wind * (FreezeC - AirC) / (1 + .4 * (SeaC - FreezeC)));

        // kg/m^2/s that can freeze before compression.
        public double Freeze => Predictor * Growth * .01 * Density / 3600;

        // 0..1 spray thrown aboard. heading is compass deg, speed m/s. Meeting the sea throws more, running throws none.
        public double Thrown(double heading, double speed)
        {
            double meet = Math.Cos((From - heading) * Math.PI / 180); // 1 = straight into the sea, -1 = running before it
            return Spray * Math.Min(1, Math.Max(0, .35 + .65 * speed / 5 * meet));
        }

        // Grams per second landing on one patch. (ns, nf) is the way it faces, up the share that faces the sky.
        public double Deposit(in Patch p, double heading, double speed)
        {
            double a = (From - heading) * Math.PI / 180;                        // rad, wind direction seen from the boat
            double face = Math.Max(0, p.NS * Math.Sin(a) + p.NF * Math.Cos(a)); // 0..1, how squarely the face meets it
            double wet = Flux * Thrown(heading, speed) * p.Open * Math.Min(1, face + p.Up) * Math.Exp(-p.U / 6); // kg/m^2/s of spray
            return Math.Min(wet, Freeze) * p.Area * Rate * 1000;                // freezing can never exceed the water that arrived
        }
    }
}
