using System;

class Calc
{
    static void Main()
    {
        string line = Console.ReadLine();
        int n = int.Parse(line);
        foreach (var i in new[] { 1, 2, 3 })
        {
            Console.WriteLine(n * i);
        }
    }
}
