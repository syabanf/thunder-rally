namespace TR
{
    /// One entrant and its race progress.
    public class Racer
    {
        public CarController car;
        public string name;
        public int seat;                // place on the grid, the same on every machine
        public int id;                  // 0 for computer drivers
        public bool isPlayer;
        public ItemHolder items;

        public int lap;                 // 0 until the line is crossed for the first time
        public float lastDistance;
        public float lapStart, lastLap, bestLap, finishTime;
        public bool finished;
        public int place;
        public float trackLength;

        public float Progress => (lap - 1) * trackLength + car.LapDistance;
    }
}
