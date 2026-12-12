# Design direction: considered, compact and accessible

This is a design brief, not a manufactured device or validated enclosure. Sentinel should be a desirable personal tool. Accessibility deserves the same attention to materials, proportions, feel and interaction as any other consumer product.

## A quiet physical presence

Explore a pocket-sized, softly rounded companion with a diffuse fog orb, restrained surface detail and comfortable grip. The ambition is the care and simplicity associated with Jony Ive's industrial design, without copying a particular product or implying affiliation. Compare an affordable molded enclosure with more expensive finishes before selecting materials. Appearance must not make the device unaffordable.

The orb is one way to communicate state. Every essential state must also be available through speech, distinct sounds or optional haptics. Provide adjustable brightness and a motion-free mode. A tactile stop control must be easy to locate and distinguish from other controls; provide an equivalent hands-free stop path for people who cannot press it. Explore easy-grip, distinguishable connectors, strain relief and a stable docking option. Validate these with people with different visual, auditory, mobility and cognitive access needs.

## Can the KVM become smaller?

The existing NanoKVM-USB enclosure is already listed at **57 × 25 × 23 mm**. It provides HDMI capture and keyboard/mouse transport. This is a useful compact reference, not a dimension promise for the complete Sentinel accessory. [Manufacturer specifications](https://wiki.sipeed.com/hardware/en/kvm/NanoKVM_USB/introduction.html).

Start by measuring and testing the stock bridge with the proposed host software. Then explore an integrated enclosure around compatible modules. A later custom circuit board could omit unused features or rearrange connectors, but requires electrical design, high-speed signal integrity, power/thermal work and manufacturing validation. Custom tooling and small production runs can cost more than a stock bridge. No custom PCB, mechanical CAD or working integrated prototype exists yet.

The physical budget includes the connectors and cable bend space, not just chips. HDMI loop-through can preserve the user's monitor; removing it to save space changes the connection workflow. Ordinary USB-C data ports do not provide screen video. A single target cable requires compatible video output and a suitable capture design. An existing small KVM is not an LLM computer: software must run on a paired processing device, or a larger standalone unit must carry its own compute, memory and battery.

## Questions to solve together

- Can a readily available capture/HID module reduce volume and total cost while preserving monitor access and dependable stop behavior?
- Can the first optional bridge use USB power and avoid a battery, while the portable standalone option retains one?
- Which enclosure shape, tactile landmarks and connector arrangements work across limited dexterity, low vision and nonvisual use?
- Can a simple illuminated surface deliver the desired orb without requiring an expensive screen?
- What are measured capture latency, case temperature, power use and cable requirements in an actual working assembly?

Bring dimensions, part links, measured results, drawings or alternative architectures. The design is open to better ideas. See [contributing](../CONTRIBUTING.md) and the [hardware research](HARDWARE.md).
