using System;
using System.Threading.Tasks;

public class Worker
{
    public async Task RunAsync()
    {
        await Task.Delay(100);
        Console.WriteLine("done");
    }
}
