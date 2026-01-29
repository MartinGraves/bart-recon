
Pulseq to TOPPE

i) Create the pulse sequence, e.g., run 

Write2DGRE.m that produces gre2.seq. Note that this has to have TRID labels (see )

https://github.com/HarmonizedMRI/SequenceExamples-GE/tree/main/pge2

Plot gre2.seq, e.g., pulseq_viewer(seq, 'TR', 20e-3) [D:\Repos\pulseq-sequences\matlab\pulseq_viewer.m]

Convert to a PulCeq sequence object (ceq):
>> ceq = seq2ceq('gre2d.seq');

Inspect the sequence using pge2.plot(), pge2.check()  and pge2.validate()

iii) Write the .pge file:
>> pge2.writeceq(ceq, 'gre2d.pge', 'sysGE', sysGE);

The gre2d.pge is then copied into the TOPPE ESE directory

~/TOPPE/v7/TOPPEpsdSourceCode-2.5.2.0/v7>

gre2.pg is then referenced in pge0.entry. Both pge0.entry and gre2d.pge needs to be copied onto the scanner

> more pge0.entry
1
gre2d.pge

pge%d.entry is referenced in pulseq.e


(base) mjg40@ZEN:~/TOPPE/v7/TOPPEpsdSourceCode-2.5.2.0/v7> grep pge%d.entry *.e

cvdesc(opuser1, "Determines pge .entry file name (pge<CV1>.entry). Non-negative integer.");
cvdef(opuser1, 0);
opuser1 = 0;      /* default */
cvmin(opuser1, 0);
cvmax(opuser1, 999999);


int pge_autolock = 0;
int pge_sor_offset = 45;
int pge_ssi = 100;
int pge_trigger_channel = 6;

@host TPpredownload
#ifdef SIM
pulseq.e:sprintf(pgeEntryFile, "pge%d.entry", (INT) opuser1);  /* SW >= 30.0 */
#else
pulseq.e:sprintf(pgeEntryFile, "/usr/g/research/cuh/mjg40/TOPPE/2dfast/pge%d.entry", (INT) opuser1);  /* SW >= 30.0 */
#endif

@host TPcveval
#ifdef SIM
pulseq.e:sprintf(pgeEntryFile, "pge%d.entry", (INT) opuser1);  /* SW >= 30.0 */
#else
pulseq.e:sprintf(pgeEntryFile, "/usr/g/research/cuh/mjg40/TOPPE/2dfast/pge%d.entry", (INT) opuser1);  /* SW >= 30.0 */
#endif
fprintf(stderr,"\predownload(): pgeEntryFile = %s\n", pgeEntryFile);
if (TPSUCCESS != read_entry(pgeEntryFile, &entry)) {
    epic_error(use_ermes, "Error in read_entry when reading pge entry file",0,0);
    return FAILURE;
};

PulCeq.c contains read_entry()

/* rhrecon */
if(pge_sor_offset > 0.0)
    rhrecon = 100 * (int)pge_sor_offset + (int)opuser1;
else
    rhrecon = 0;


Creating the Pulseq file
The key points to keep in mind when creating a .seq file for the pge2 interpreter are summarized here.

Define segments (block groups) by adding TRID labels
As in tv6, we define a 'segment' as a consecutive sub-sequence of Pulseq blocks that are always executed together, such as a TR or a magnetization preparation section. The GE interpreter needs this information to construct the sequence.

To clarify this concept, we define the following:

base block: A Pulseq block with normalized waveform amplitudes. The base blocks are the fundamental building blocks, or 'atoms', of the sequence.
virtual segment: A sequence of base blocks in a particular order (with normalized amplitudes). You can think of this as an abstract segment.
segment instance: a segment realization/occurrence within the pulse sequence, with specified waveform amplitudes and phase/frequency offsets. A pulse sequence typically contains multiple instances of any given virtual segment:
Segment illustration

In pratice, this means that you must mark the beginning of each segment in the sequence with the TRID label in the Pulseq toolbox. Example:

inversionVirtualSegmentID = 4;  % any unique integer, in no particular order
imagingVirtualSegmentID = 2;

% Play an instance of the inversion virtual segment
seq.addBlock(rf_inv, mr.makeDelay(1), mr.makeLabel('SET', 'TRID', inversionVirtualSegmentID));

for i = 1:Ny
    % Play an instance of the imaging virtual segment
    seq.addBlock(rf, gz, mr.makeLabel('SET', 'TRID', virtualSegmentID));
    ...
    seq.addblock(gxPre, mr.scaleGrad(gy, (i-Ny/2-1)/(Ny/2)));
    seq.addBlock(gx, adc);
    seq.addblock(gxSpoil, mr.scaleGrad(gy, -(i-Ny/2-1)/(Ny/2)));
    ...
end
See also the examples included in this repository. The TRID can be any unique positive integer, in no particular order. The TRID labels the virtual segment, NOT the segment instance.

When assigning TRID labels, follow these rules:

Add a TRID label to the first block in a segment.
Gradient waveforms must ramp to zero at the beginning and end of a segment.
Dynamic sequence changes that do not require the creation of an additional (unique) TRID label:

gradient/RF amplitude scaling
RF/receive phase
duration of a pure delay block (block containing only a delay event)
gradient rotation
Dynamic sequence changes that do require a separate segment (TRID) to be assigned:

waveform shape or duration
block execution order within a segment
duration of any of the blocks within a segment, unless it is a pure delay block
Other things to note:

The interpreter inserts a 117us dead time (gap) at the end of each segment instance. Please account for this when creating your .seq file. (Actually, this gap is adjustable on the scanner -- it is equal to 17us plus the ssi time.)
Each virtual segment takes up waveform memory in hardware, so it is generally good practice to divide your sequence into as few virtual segments as possible, each being as short as possible.
Set system hardware parameters
Raster times:
Unlike tv6, the waveforms in the .seq file are NOT interpolated to 4us, but are instead placed directly onto the hardware. This is far more memory efficient and generally more accurate. Therefore, the following raster time requirements must be met in the .seq file:

gradient raster time must be on a 4us boundary
RF raster time must be on a 2us boundary
ADC raster time must be an integer multiple of 2us
block duration must be a on a 4us boundary
Event delays:

gradient event delays must be an integer multiple of 4us
RF event delays must be an integer multiple of 2us
ADC event delays must be an integer multiple of 1us
Minimum gaps before and after RF/ADC events:
Like on other vendors, there is some time required to turn on/off the RF amplifier and ADC card. To our knowledge, on GE these are:

Time to turn RF amplifier ON = 72us             # RF dead time
Time to turn RF amplifier OFF = 54us            # RF ringdown time
Time to turn ADC ON = 40us                      # ADC dead time
Time to turn ADC OFF = 0us
The key thing to note is that the dead/ringdown intervals from one RF/ADC event must not overlap with those from another RF/ADC event.

Also note that these times do NOT necessarily correspond to the values of rfDeadTime, rfRingdownTime, and adcDeadTime you should use when creating the .seq file. While the Pulseq MATLAB toolbox encourages the insertion of RF/ADC dead/ringdown times at the beginning and end of each block, this is generally not necessary on GE, and it is perfectly ok to override that behavior to make the sequence more time-efficient.

Examples:

sys = mr.opts('maxGrad', 40, 'gradUnit','mT/m', ...
              'maxSlew', 180, 'slewUnit', 'T/m/s', ...
              'rfDeadTime', 100e-6, ...
              'rfRingdownTime', 60e-6, ...
              'adcDeadTime', 40e-6, ...
              'adcRasterTime', 2e-6, ...
              'rfRasterTime', 2e-6, ...
              'gradRasterTime', 4e-6, ...
              'blockDurationRaster', 4e-6, ...
              'B0', 3.0);
Note, however, that it may be possible to set some or all of the various dead- and ringdown times to 0 as long as there is a gap in the previous/subsequent block to allow time to turn on/off RF and ADC events. This is because the block boundaries 'disappear' inside a segment. If you know this to be the case, you may want to try the following, more time-efficient, alternative:

sys = mr.opts('maxGrad', 40, 'gradUnit','mT/m', ...
              'maxSlew', 180, 'slewUnit', 'T/m/s', ...
              'rfDeadTime', 0, ...
              'rfRingdownTime', 0, ...
              'adcDeadTime', 0, ...
              'adcRasterTime', 2e-6, ...
              'rfRasterTime', 2e-6, ...
              'gradRasterTime', 4e-6, ...
              'blockDurationRaster', 4e-6, ...
              'B0', 3.0);
If this results in overlapping RF/ADC dead/ringdown times, you would then adjust the timing as needed by modifying the event delays and block durations when creating the .seq file.

Additional recommendations
Pre-define events outside of the main loop in your .seq file creation script. GE sequences are built on the idea that there is a small set of pre-defined RF/gradient events, that repeat many times throughout the sequence except with (possibly) varying amplitudes, phase offsets, or (gradient) rotation; these pre-defined events give rise to the base blocks described above. It is therefore highly recommended to define events once, and then use mr.scaleGrad() to scale them as needed inside the main loop. This ensures proper detection of the base blocks during the seq2ceq.m conversion stage; if creating independent events inside the main loop using repeated calls to, e.g., mr.makeTrapezoid(), the resulting trapezoids generally do not have identical shapes and are therefore not instances of a shared base block.

Avoid setting waveform amplitudes to exactly zero -- instead, set to eps or a similarly small number. This is recommended because the Pulseq toolbox may not recognize, e.g., a zero-amplitude trapezoid as exactly that, which is in conflict with the GE sequence model.

Use rotation events, rather than rotating gradients manually or using the older mr.rotate or mr.rotate3D functions (in the core Pulseq toolbox). Rotation events are a new feature in Pulseq, see pulseq/pulseq#117. NB! The rotation is applied to the entire segment as a whole. In other words, the interpreter cannot rotate each block within a segment independently. If a segment contains multiple blocks with different rotation matrices, only the last of the non-identity rotations are applied. If you find this to be the case, redesign the segment definitions to achieve the desired rotations.

Check your sequence using pge2.validate(), and plot the Ceq object using pge2.plot(). This helps catch errors before simulating in WTools or scanning.

Sequence timing: Summary and further comments
When loading a segment, the interpreter inserts a 117us dead time at the end of each segment.
The default values for rfDeadTime, rfRingdownTime, and adcDeadTime in the Pulseq MATLAB toolbox were set with Siemens scanners in mind, and as just discussed, setting them to 0 can in fact be a preferred option in many cases for GE users. This is because the default behavior in the Pulseq toolbox is to quietly insert corresponding gaps at the start end end of each block, however this is not necessary on GE since the block boundaries 'disappear' within a segment.
In the internal sequence representation used by the interpreter, RF and ADC events are delayed by about 100us to account for gradient delays. Depending on the sequence details, you may need to extend the segment duration to account for this.
The pge2.check() and pge2.validate() functions help to catch many issues before attempting to simulate or run on the scanner.

Safety management
PNS
This is currently built in to the MATLAB function pge2.check().

Gradient and RF subsystem protection, and patient SAR
This is handled for you by the interpreter, using a sliding-average estimation that parses through the first 40,000 blocks in the sequence (or until the end of the scan is reached, whichever comes first). It is your responsibility to ensure that the gradient/RF power in the remainder of the sequence does not exceed that in the first 40,000 blocks. This limit (40,000) is due to apparent memory limitations and has been determined empirically.


