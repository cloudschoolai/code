// Quantum random bit. Run it in VS Code with the Microsoft Quantum Development Kit extension.
operation Main() : Result {
    use qubit = Qubit();      // starts in state |0>
    H(qubit);                 // superposition: 50% Zero, 50% One
    let bit = M(qubit);       // measuring picks one of them
    Reset(qubit);             // give the qubit back clean
    return bit;
}
