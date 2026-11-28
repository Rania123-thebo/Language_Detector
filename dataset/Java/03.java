package com.example.shapes;

public abstract class Shape {
    protected final String label;

    public Shape(String label) {
        this.label = label;
    }

    public abstract double area();

    @Override
    public String toString() {
        return label + " area=" + area();
    }
}
