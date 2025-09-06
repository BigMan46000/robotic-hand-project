// Micro:bit + Kitronik 16-Channel Servo Controller (PCA9685)
// UART delimiter: '#'  (send commands like "open#")
// New: paper, scissors, bird; and RPS game via "rps:<move>#"

// ------------------------ Servo State ------------------------
let currentThumb = 0
let currentIndex = 0
let currentMiddle = 0
let currentRing = 0
let currentPinky = 0

const STEP = 8
const FRAME_MS = 15
const DEBOUNCE_MS = 300
let lastGesture = ""
let lastChangeMs = 0

// ------------------------ Calibrated Poses ------------------------
// Keep these angles in sync with your real calibration.
const POSES: { [k: string]: [number, number, number, number, number] } = {
    // thumb, index, middle, ring, pinky
    open:    [0,   0,   0,   0,   0],
    close:   [160, 120, 160, 160, 160],
    peace:   [160, 0,   0,   160, 160],
    rock:    [170, 0,   170, 170, 0],
    thumbs:  [0,   160, 160, 160, 160],
    point:   [160, 0,   160, 160, 160],

    // New aliases for RPS
    paper:   [0,   0,   0,   0,   0],       // same as open
    scissors:[160, 0,   0,   160, 160],     // same as peace

    // New "flip the bird": middle up, others down
    bird:    [160, 160, 0,   160, 160],
}

// ------------------------ Hardware Helpers ------------------------
function writeAngles(th: number, i: number, m: number, r: number, p: number) {
    kitronik_i2c_16_servo.servoWrite(kitronik_i2c_16_servo.Servos.Servo1, th)
    kitronik_i2c_16_servo.servoWrite(kitronik_i2c_16_servo.Servos.Servo2, i)
    kitronik_i2c_16_servo.servoWrite(kitronik_i2c_16_servo.Servos.Servo3, m)
    kitronik_i2c_16_servo.servoWrite(kitronik_i2c_16_servo.Servos.Servo4, r)
    kitronik_i2c_16_servo.servoWrite(kitronik_i2c_16_servo.Servos.Servo5, p)
}

function animateTo(th: number, i: number, m: number, r: number, p: number) {
    let moving = true
    while (moving) {
        moving = false
        if (currentThumb != th)   { currentThumb  += (currentThumb  < th) ? STEP : -STEP; if (Math.abs(currentThumb  - th) < STEP) currentThumb  = th; moving = true }
        if (currentIndex != i)    { currentIndex += (currentIndex   < i)  ? STEP : -STEP; if (Math.abs(currentIndex   - i)  < STEP) currentIndex = i;  moving = true }
        if (currentMiddle != m)   { currentMiddle+= (currentMiddle  < m) ? STEP : -STEP; if (Math.abs(currentMiddle  - m) < STEP) currentMiddle = m; moving = true }
        if (currentRing != r)     { currentRing  += (currentRing    < r) ? STEP : -STEP; if (Math.abs(currentRing    - r) < STEP) currentRing   = r; moving = true }
        if (currentPinky != p)    { currentPinky += (currentPinky   < p) ? STEP : -STEP; if (Math.abs(currentPinky   - p) < STEP) currentPinky  = p; moving = true }
        writeAngles(currentThumb, currentIndex, currentMiddle, currentRing, currentPinky)
        basic.pause(FRAME_MS)
    }
}

function goPose(name: string) {
    const pose = POSES[name]
    if (!pose) return
    animateTo(pose[0], pose[1], pose[2], pose[3], pose[4])
}

// ------------------------ UI Helpers ------------------------
function showIconFor(g: string) {
    switch (g) {
        case "open":
        case "paper":
            basic.showIcon(IconNames.Happy); break
        case "close":
            basic.showIcon(IconNames.Square); break
        case "peace":
        case "scissors":
            basic.showLeds(`
                . . . . .
                . # . # .
                . . . . .
                . . . . .
                . . . . .
            `); break
        case "rock":
            basic.showIcon(IconNames.Diamond); break
        case "thumbs":
            basic.showArrow(ArrowNames.North); break
        case "point":
            basic.showArrow(ArrowNames.East); break
        case "bird":
            // Fun custom icon (middle "finger")
            basic.showLeds(`
                . . # . .
                . . # . .
                # # # # #
                . . # . .
                . . # . .
            `); break
        default:
            basic.showIcon(IconNames.SmallSquare)
    }
}

function debounceOk(name: string): boolean {
    const now = control.millis()
    if (name == lastGesture && now - lastChangeMs < DEBOUNCE_MS) return false
    lastGesture = name
    lastChangeMs = now
    return true
}

// ------------------------ Main Gesture Dispatcher ------------------------
function applyGesture(name: string) {
    const g = name.trim().toLowerCase()
    if (!debounceOk(g)) return

    if (POSES[g]) {
        goPose(g)
        showIconFor(g)
        return
    }

    // RPS command: "rps:rock" / "rps:paper" / "rps:scissors"
    if (g.startsWith("rps:")) {
        const choice = g.split(":")[1]
        playRPS(choice)
        return
    }

    // Unknown: ignore
}

// ------------------------ Rock-Paper-Scissors ------------------------
const RPS_CHOICES = ["rock", "paper", "scissors"]

function rpsBeats(a: string, b: string): number {
    // returns 1 if a beats b, 0 if tie, -1 if a loses to b
    if (a == b) return 0
    if ((a == "rock" && b == "scissors") ||
        (a == "scissors" && b == "paper") ||
        (a == "paper" && b == "rock")) return 1
    return -1
}

function poseForRPS(move: string): string {
    if (move == "rock") return "rock"
    if (move == "paper") return "paper"
    if (move == "scissors") return "scissors"
    return "open"
}

function playRPS(userMove: string) {
    const u = userMove.trim().toLowerCase()
    if (RPS_CHOICES.indexOf(u) < 0) {
        basic.showString("RPS?")
        return
    }
    const comp = RPS_CHOICES[Math.randomRange(0, RPS_CHOICES.length - 1)]

    // Show user move, then computer move
    goPose(poseForRPS(u)); showIconFor(u); basic.pause(700)
    goPose(poseForRPS(comp)); showIconFor(comp); basic.pause(700)

    // Result
    const result = rpsBeats(u, comp)
    if (result > 0) { basic.showIcon(IconNames.Yes) }
    else if (result == 0) { basic.showIcon(IconNames.Asleep) }
    else { basic.showIcon(IconNames.No) }

    // Return to open
    basic.pause(700)
    goPose("open")
    basic.showIcon(IconNames.Heart)
}

// ------------------------ BLE + Buttons ------------------------
basic.showIcon(IconNames.Heart)

bluetooth.onBluetoothConnected(function () { basic.showIcon(IconNames.Yes) })
bluetooth.onBluetoothDisconnected(function () {
    basic.showIcon(IconNames.No); basic.pause(800); basic.showIcon(IconNames.Heart)
})

// Use HASH as delimiter (reliable cross-platform)
bluetooth.onUartDataReceived(serial.delimiters(Delimiters.Hash), function () {
    const line = bluetooth.uartReadUntil(serial.delimiters(Delimiters.Hash))
    applyGesture(line)
})

// Local quick controls
input.onButtonPressed(Button.A, function () { applyGesture("open") })
input.onButtonPressed(Button.B, function () { applyGesture("close") })

// Home pose
applyGesture("open")
