// Run with the .NET 10 SDK, no project file needed:  dotnet run Temperature.cs -- 21.5
using System.Globalization;

if (args.Length != 1 ||
    !double.TryParse(args[0], NumberStyles.Float, CultureInfo.InvariantCulture, out var celsius))
{
    Console.Error.WriteLine("Usage: dotnet run Temperature.cs -- <celsius>");
    return 1;
}

var reading = new Reading(celsius);
Console.WriteLine($"{reading.Celsius} C = {reading.Fahrenheit:F1} F");
return 0;

record Reading(double Celsius)
{
    public double Fahrenheit => Celsius * 9 / 5 + 32;
}
