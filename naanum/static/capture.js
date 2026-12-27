// Runs beside the page and hands over the sound of the microphone. The same few lines Sarvam's kit makes on the fly, kept
// in a file of our own so that the page never has to run code from anywhere else.
class Capture extends AudioWorkletProcessor {
  process(inputs) {
    const channel = inputs[0]?.[0];
    if (channel) this.port.postMessage(channel.slice(0));
    return true;
  }
}
registerProcessor('capture', Capture);
