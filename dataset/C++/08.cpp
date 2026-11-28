struct P {
    int x;
    P() : x(0) {}
    bool operator==(const P& o) const { return x == o.x; }
};
