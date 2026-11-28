using System;
using System.Collections.Generic;
using System.Linq;

namespace Shop
{
    public class Cart
    {
        private readonly List<decimal> prices = new List<decimal>();

        public void Add(decimal p) => prices.Add(p);
        public decimal Total() => prices.Sum();
    }
}
