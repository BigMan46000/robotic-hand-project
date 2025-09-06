// MakeCode: add Bluetooth extension and enable UART service
// Requires Kitronik 16-servo extension: KitronikLtd/pxt-kitronik-i2c-16-servo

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
            if (Math.abs(currentThumb - th) < STEP) currentThumb = th
            moving = true
        }
        if (currentIndex != i) {
            currentIndex += (currentIndex < i) ? STEP : -STEP
            if (Math.abs(currentIndex - i) < STEP) currentIndex = i
            moving = true
        }
        if (currentMiddle != m) {
            currentMiddle += (currentMiddle < m) ? STEP : -STEP
            if (Math.abs(currentMiddle - m) < STEP) currentMiddle = m
            moving = true
        }
        if (currentRing != r) {
            currentRing += (currentRing < r) ? STEP : -STEP
            if (Math.abs(currentRing - r) < STEP) currentRing = r
            moving = true
        }
        if (currentPinky != p) {
            currentPinky += (currentPinky < p) ? STEP : -STEP
            if (Math.abs(currentPinky - p) < STEP) currentPinky = p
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
    } else if (cleaned == "close") {
        animateTo(160, 120, 160, 160, 160)
        basic.showIcon(IconNames.Square)
    } else if (cleaned == "peace") {
        animateTo(160, 0, 0, 160, 160)
        basic.showLeds(`
            . . . . .
            . # . # .
            . . . . .
            . . . . .
            . . . . .
        `)
    } else if (cleaned == "rock") {
        animateTo(160, 0, 160, 160, 0)
        basic.showIcon(IconNames.Diamond)
    } else if (cleaned == "thumbs") {
        animateTo(0, 160, 160, 160, 160)
        basic.showArrow(ArrowNames.North)
    } else if (cleaned == "point") {
        animateTo(160, 0, 160, 160, 160)
        basic.showArrow(ArrowNames.East)
    } else {
        return
    }

    lastGesture = cleaned
    lastChangeMs = now
}

bluetooth.onUartDataReceived(serial.delimiters(Delimiters.NewLine), function () {
    const line = bluetooth.uartReadUntil(serial.delimiters(Delimiters.NewLine))
    applyGesture(line)
})

// Optional local test buttons
input.onButtonPressed(Button.A, function () { applyGesture("open") })
input.onButtonPressed(Button.B, function () { applyGesture("close") })
input.onButtonPressed(Button.AB, function () { applyGesture("peace") })

basic.showIcon(IconNames.Heart)
applyGesture("open")
