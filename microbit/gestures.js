// Requires extension: KitronikLtd/pxt-kitronik-i2c-16-servo

// Servo channels (SV1..SV5) map to Thumb, Index, Middle, Ring, Pinky
// Angles per calibration
//  open:   0,   0,   0,   0,   0
//  close:  160, 120, 160, 160, 160
//  peace:  160, 0,   0,   160, 160
//  rock:   160, 0,   160, 160, 0
//  thumbs: 0,   160, 160, 160, 160
//  point:  160, 0,   160, 160, 160

let currentThumb = 0
let currentIndex = 0
let currentMiddle = 0
let currentRing = 0
let currentPinky = 0

let lastGesture = ""
let lastChangeMs = 0
const DEBOUNCE_MS = 300
const STEP = 8
const FRAME_MS = 15

function writeAngles(th: number, i: number, m: number, r: number, p: number) {
    kitronik_i2c_16_servo.servoWrite(Servos.Servo1, th)
    kitronik_i2c_16_servo.servoWrite(Servos.Servo2, i)
    kitronik_i2c_16_servo.servoWrite(Servos.Servo3, m)
    kitronik_i2c_16_servo.servoWrite(Servos.Servo4, r)
    kitronik_i2c_16_servo.servoWrite(Servos.Servo5, p)
}

function animateTo(th: number, i: number, m: number, r: number, p: number) {
    let moving = true
    while (moving) {
        moving = false

        if (currentThumb != th) {
            currentThumb += (currentThumb < th) ? STEP : -STEP
            if ((currentThumb < th && currentThumb > th - STEP) || (currentThumb > th && currentThumb < th + STEP)) currentThumb = th
            moving = true
        }
        if (currentIndex != i) {
            currentIndex += (currentIndex < i) ? STEP : -STEP
            if ((currentIndex < i && currentIndex > i - STEP) || (currentIndex > i && currentIndex < i + STEP)) currentIndex = i
            moving = true
        }
        if (currentMiddle != m) {
            currentMiddle += (currentMiddle < m) ? STEP : -STEP
            if ((currentMiddle < m && currentMiddle > m - STEP) || (currentMiddle > m && currentMiddle < m + STEP)) currentMiddle = m
            moving = true
        }
        if (currentRing != r) {
            currentRing += (currentRing < r) ? STEP : -STEP
            if ((currentRing < r && currentRing > r - STEP) || (currentRing > r && currentRing < r + STEP)) currentRing = r
            moving = true
        }
        if (currentPinky != p) {
            currentPinky += (currentPinky < p) ? STEP : -STEP
            if ((currentPinky < p && currentPinky > p - STEP) || (currentPinky > p && currentPinky < p + STEP)) currentPinky = p
            moving = true
        }

        writeAngles(currentThumb, currentIndex, currentMiddle, currentRing, currentPinky)
        basic.pause(FRAME_MS)
    }
}

function applyGesture(name: string) {
    const now = control.millis()
    const cleaned = name.trim().toLowerCase()

    if (cleaned == lastGesture && now - lastChangeMs < DEBOUNCE_MS) return

    if (cleaned == "open") {
        animateTo(0, 0, 0, 0, 0)
        basic.showIcon(IconNames.Happy)
    } else if (cleaned == "close" || cleaned == "closed" || cleaned == "fist") {
        animateTo(160, 120, 160, 160, 160)
        basic.showIcon(IconNames.Square)
    } else if (cleaned == "peace" || cleaned == "v") {
        animateTo(160, 0, 0, 160, 160)
        basic.showLeds(`
            . . . . .
            . # . # .
            . . . . .
            . . . . .
            . . . . .
        `)
    } else if (cleaned == "rock" || cleaned == "horns" || cleaned == "rock_on") {
        animateTo(160, 0, 160, 160, 0)
        basic.showIcon(IconNames.Diamond)
    } else if (cleaned == "thumbs" || cleaned == "thumbs up" || cleaned == "thumbsup") {
        animateTo(0, 160, 160, 160, 160)
        basic.showArrow(ArrowNames.North)
    } else if (cleaned == "point" || cleaned == "pointing" || cleaned == "index") {
        animateTo(160, 0, 160, 160, 160)
        basic.showArrow(ArrowNames.East)
    } else {
        return
    }

    lastGesture = cleaned
    lastChangeMs = now
}

serial.onDataReceived(serial.delimiters(Delimiters.NewLine), function () {
    const line = serial.readUntil(serial.delimiters(Delimiters.NewLine))
    applyGesture(line)
})

input.onButtonPressed(Button.A, function () { applyGesture("open") })
input.onButtonPressed(Button.B, function () { applyGesture("close") })
input.onButtonPressed(Button.AB, function () { applyGesture("peace") })

basic.showIcon(IconNames.Heart)
applyGesture("open")
